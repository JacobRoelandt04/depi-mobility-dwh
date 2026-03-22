import pandas as pd
from util import log_message

def load_dim_counting_point(csv_path, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df_bron = pd.read_csv(csv_path, sep=';', low_memory=False)
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df_final = df_bron.drop_duplicates(subset=['id']).copy()

    try:
        log_message("LocationKeys uit DimLocation halen...", "INFO", tabs=1)
        db_locs = pd.read_sql("SELECT LocationKey, Zipcode, Municipality FROM DimLocation", engine)
    except ValueError as e:
        log_message(f"Kon LocationKey niet uit DimLocation halen: {e}", "FOUT", tabs=1)
        return
    
    df_final['PostalCode'] = df_final['PostalCode'].astype(str).str.strip().str.replace('.0', '', regex=False)
    db_locs['Zipcode'] = db_locs['Zipcode'].astype(str).str.strip().str.replace('.0', '', regex=False)

    df_final['M_match'] = df_final['Municipality'].astype(str).str.lower().str.strip()
    db_locs['M_match'] = db_locs['Municipality'].astype(str).str.lower().str.strip()

    # Jouw originele inner join
    df_final = df_final.merge(db_locs, left_on=['PostalCode', 'M_match'], right_on=['Zipcode', 'M_match'], how='inner')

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

    target_columns = [
        'counting_point_id', 'custom_id', 'counting_point_name', 'Latitude', 'Longitude', 
        'First_data', 'Granularity', 'Directional', 'Direction_name_in', 'Direction_name_out', 
        'Domain_id', 'Domain_name', 'Description', 'LocationKey'
    ]

    try:
        log_message("Bestaande entries opzoeken in DWH...", "INFO", tabs=1)
        existing = pd.read_sql("SELECT counting_point_id FROM DimCountingPoint", engine)['counting_point_id'].astype(str).tolist()
        df_to_load = df_final[~df_final['counting_point_id'].astype(str).isin(existing)]
    except ValueError as e:
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        df_to_load = df_final

    if not df_to_load.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_to_load),tabs=1)
        log_message("Schrijven naar DimCountingPoint...", "INFO", tabs=1)
        df_to_load[target_columns].to_sql('DimCountingPoint', engine, if_exists='append', index=False)
        log_message("DimCountingPoint geupdatet", "SUCCES", tabs=1)
    else:
        log_message("Geen nieuwe entries", "INFO", tabs=1)

def load_fact_countings(csv_path, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df_fact = pd.read_csv(csv_path, sep=';', low_memory=False)

    # 1. Check of de kolommen überhaupt bestaan. 
    # Als ze er niet zijn, maken we ze even leeg aan zodat de rest van de code niet crasht.
    required_cols = ['date_registration', 'directionINCounts', 'directionOUTCounts', 'totalCounts']
    for col in required_cols:
        if col not in df_fact.columns:
            df_fact[col] = None

    # 2. Gooi alle rijen weg die GEEN datum hebben (de 247 'lege' palen)
    # De Dimensie (356) is al gevuld door de andere functie, Fact mag alleen echte data hebben.
    df_fact = df_fact.dropna(subset=['date_registration'])

    if df_fact.empty:
        log_message("Geen meetgegevens gevonden om te verwerken.", "INFO", tabs=1)
        return

    try:
        log_message("Counting_point_keys uit DimCountingPoint halen...", "INFO", tabs=1)
        df_dim = pd.read_sql("SELECT Counting_point_key, counting_point_id FROM DimCountingPoint", engine)
    except ValueError as e:
        log_message(f"Kon Counting_point_keys niet uit DimCountingPoint halen: {e}", "FOUT", tabs=1)
        return
    
    df_fact['id_match'] = df_fact['id'].astype(str).str.strip()
    df_dim['id_db_match'] = df_dim['counting_point_id'].astype(str).str.strip()
    
    # Merge om de foreign key (Counting_point_key) te krijgen
    df_fact = df_fact.merge(df_dim, left_on='id_match', right_on='id_db_match', how='inner')

    # Datum omzetten naar DateKey (YYYYMMDD)
    df_fact['DateKey'] = pd.to_datetime(df_fact['date_registration']).dt.strftime('%Y%m%d').astype(int)
    
    # Hernoemen naar de namen in jouw SQL DDL
    df_fact = df_fact.rename(columns={
        'directionINCounts': 'Direction_in_counts', 
        'directionOUTCounts': 'Direction_out_counts', 
        'totalCounts': 'Total_counts'
    })

    # Selecteer enkel de kolommen die echt in de FactCountings tabel horen
    target_cols = ['Counting_point_key', 'DateKey', 'Direction_in_counts', 'Direction_out_counts', 'Total_counts']
    df_to_load = df_fact[target_cols].copy()

    # Zet alles om naar de juiste types voor SQL
    df_to_load['Direction_in_counts'] = pd.to_numeric(df_to_load['Direction_in_counts'], errors='coerce').fillna(0).astype(int)
    df_to_load['Direction_out_counts'] = pd.to_numeric(df_to_load['Direction_out_counts'], errors='coerce').fillna(0).astype(int)
    df_to_load['Total_counts'] = pd.to_numeric(df_to_load['Total_counts'], errors='coerce').fillna(0).astype(int)

    if not df_to_load.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_to_load), tabs=1)
        log_message("Schrijven naar FactCountings...", "INFO", tabs=1)
        df_to_load.to_sql('FactCountings', engine, if_exists='append', index=False, chunksize=5000)
        log_message("FactCountings geupdatet", "SUCCES", tabs=1)