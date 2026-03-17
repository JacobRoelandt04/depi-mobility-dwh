import pandas as pd
from util import log_message

def load_dim_counting_point(csv_path, engine):
    """Laadt unieke telpalen in DimCountingPoint."""
    df_bron = pd.read_csv(csv_path, sep=';', low_memory=False)
    
    # 1. Unieke palen identificeren
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df_final = df_bron.drop_duplicates(subset=['id']).copy()

    # 2. Locatie matching
    db_locs = pd.read_sql("SELECT LocationKey, Zipcode, Municipality FROM DimLocation", engine)
    df_final['PostalCode'] = df_final['PostalCode'].astype(str).str.strip()
    db_locs['Zipcode'] = db_locs['Zipcode'].astype(str).str.strip()
    df_final['M_match'] = df_final['Municipality'].astype(str).str.lower().str.strip()
    db_locs['M_match'] = db_locs['Municipality'].astype(str).str.lower().str.strip()

    df_final = df_final.merge(db_locs, left_on=['PostalCode', 'M_match'], right_on=['Zipcode', 'M_match'], how='inner')

    # 3. Transformaties en hernoemen naar DDL-namen
    df_final['First_data'] = pd.to_datetime(df_final['firstData'], errors='coerce', utc=True).dt.strftime('%Y-%m-%d')
    df_final['Directional'] = df_final['directional'].apply(lambda x: 1 if str(x).lower() in ['true', '1', 'yes'] else 0)
    
    df_final = df_final.rename(columns={
        'id': 'counting_point_id', 
        'customId': 'custom_id', 
        'name': 'counting_point_name',
        'latitude': 'Latitude', 
        'longitude': 'Longitude', 
        'granularity': 'Granularity',
        'domain_id': 'Domain_id', 
        'domain_name': 'Domain_name', 
        'description': 'Description',
        'directionNameIN': 'Direction_name_in', 
        'directionNameOUT': 'Direction_name_out'
    })

    # Exacte kolomselectie voor DimCountingPoint
    target_columns = [
        'counting_point_id', 'custom_id', 'counting_point_name', 'Latitude', 'Longitude', 
        'First_data', 'Granularity', 'Directional', 'Direction_name_in', 'Direction_name_out', 
        'Domain_id', 'Domain_name', 'Description', 'LocationKey'
    ]
    
    # 4. Alleen nieuwe records (Anti-join)
    log_message("Bestaande counting-points opzoeken in DWH...", "INFO", tabs=1)
    existing = pd.read_sql("SELECT counting_point_id FROM DimCountingPoint", engine)['counting_point_id'].astype(str).tolist()
    df_to_load = df_final[~df_final['counting_point_id'].astype(str).isin(existing)]
    log_message(f"Nieuwe entries: {len(df_to_load)}", "RESULTAAT", tabs=1)

    log_message(f"Schrijven naar {csv_path.stem}...", "INFO", tabs=1)
    if not df_to_load.empty:
        df_to_load[target_columns].to_sql('DimCountingPoint', engine, if_exists='append', index=False)
    log_message(f"{csv_path.stem} geupdatet", "SUCCES", tabs=1)

def load_fact_countings(csv_path, engine):
    """Laadt de feitelijke tellingen in FactCountings."""
    df_bron = pd.read_csv(csv_path, sep=';', low_memory=False)

    # 1. Koppeltabel ophalen voor Surrogate Keys
    df_dim = pd.read_sql("SELECT Counting_point_key, counting_point_id FROM DimCountingPoint", engine)
    
    # 2. String-matching voor betrouwbare merge
    df_bron['id_match'] = df_bron['id'].astype(str).str.strip()
    df_dim['id_db_match'] = df_dim['counting_point_id'].astype(str).str.strip()
    
    df_fact = df_bron.merge(df_dim, left_on='id_match', right_on='id_db_match', how='inner')

    # 3. Transformaties
    df_fact['DateKey'] = pd.to_datetime(df_fact['date_registration']).dt.strftime('%Y%m%d').astype(int)
    df_fact = df_fact.rename(columns={
        'directionINCounts': 'Direction_in_counts', 
        'directionOUTCounts': 'Direction_out_counts', 
        'totalCounts': 'Total_counts'
    })

    # 4. Anti-join op Composite Key (Counting_point_key + DateKey)
    log_message("Bestaande countings opzoeken in DWH...", "INFO", tabs=1)
    existing = pd.read_sql("SELECT Counting_point_key, DateKey FROM FactCountings", engine)
    df_fact['comp'] = df_fact['Counting_point_key'].astype(str) + "_" + df_fact['DateKey'].astype(str)
    existing['comp'] = existing['Counting_point_key'].astype(str) + "_" + existing['DateKey'].astype(str)

    df_to_load = df_fact[~df_fact['comp'].isin(existing['comp'])]
    log_message(f"Nieuwe entries: {len(df_to_load)}", "RESULTAAT", tabs=1)

    # 5. Wegschrijven naar FactCountings
    log_message(f"Schrijven naar {csv_path.stem}...", "INFO", tabs=1)
    if not df_to_load.empty:
        # Volgorde conform DDL
        target_cols = ['Counting_point_key', 'DateKey', 'Direction_in_counts', 'Direction_out_counts', 'Total_counts']
        df_to_load[target_cols].to_sql('FactCountings', engine, if_exists='append', index=False, chunksize=5000)
    log_message(f"{csv_path.stem} geupdatet", "SUCCES", tabs=1)