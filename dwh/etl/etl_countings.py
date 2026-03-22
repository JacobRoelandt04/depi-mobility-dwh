import pandas as pd
from util import log_message

def load_dim_counting_point(csv_path, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df_bron = pd.read_csv(csv_path, sep=';', low_memory=False)
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    # We pakken de unieke lijst van 356 palen voor de Dimensie
    df_dim = df_bron.drop_duplicates(subset=['id']).copy()

    try:
        log_message("LocationKeys uit DimLocation halen...", "INFO", tabs=1)
        db_locs = pd.read_sql("SELECT LocationKey, Zipcode, Municipality FROM DimLocation", engine)
        
        # Data opschonen voor de join
        df_dim['PostalCode'] = df_dim['PostalCode'].astype(str).str.replace('.0', '', regex=False).str.strip()
        db_locs['Zipcode'] = db_locs['Zipcode'].astype(str).str.replace('.0', '', regex=False).str.strip()
        df_dim['M_match'] = df_dim['Municipality'].astype(str).str.lower().str.strip()
        db_locs['M_match'] = db_locs['Municipality'].astype(str).str.lower().str.strip()

        # De inner join die we nodig hebben voor de LocationKey
        df_final = df_dim.merge(db_locs, left_on=['PostalCode', 'M_match'], right_on=['Zipcode', 'M_match'], how='inner')

        # Hernoemen naar database kolommen (DDL)
        df_final = df_final.rename(columns={
            'id': 'counting_point_id', 
            'customId': 'custom_id', 
            'name': 'counting_point_name',
            'latitude': 'Latitude', 
            'longitude': 'Longitude', 
            'granularity': 'Granularity',
            'directionNameIN': 'Direction_name_in', 
            'directionNameOUT': 'Direction_name_out',
            'domain_id': 'Domain_id', 
            'domain_name': 'Domain_name', 
            'description': 'Description'
        })
        
        # Datum en Booleans fixen
        df_final['First_data'] = pd.to_datetime(df_final['firstData'], errors='coerce').dt.strftime('%Y-%m-%d')
        df_final['Directional'] = df_final['directional'].apply(lambda x: 1 if str(x).lower() in ['true', '1', 'yes'] else 0)

        target_cols = [
            'counting_point_id', 'custom_id', 'counting_point_name', 'Latitude', 'Longitude', 
            'First_data', 'Granularity', 'Directional', 'Direction_name_in', 'Direction_name_out', 
            'Domain_id', 'Domain_name', 'Description', 'LocationKey'
        ]

        log_message("Bestaande entries opzoeken in DWH...", "INFO", tabs=1)
        existing = pd.read_sql("SELECT counting_point_id FROM DimCountingPoint", engine)['counting_point_id'].astype(str).tolist()
        df_to_load = df_final[~df_final['counting_point_id'].astype(str).isin(existing)]
        
        if not df_to_load.empty:
            log_message("Nieuwe entries", "RESULTAAT", result=len(df_to_load), tabs=1)
            log_message("Schrijven naar DimCountingPoint...", "INFO", tabs=1)
            df_to_load[target_cols].to_sql('DimCountingPoint', engine, if_exists='append', index=False)
            log_message("DimCountingPoint geupdatet", "SUCCES", tabs=1)
        else:
            log_message("Geen nieuwe entries voor dimensie", "INFO", tabs=1)
            
    except Exception as e:
        log_message(f"Fout bij laden DimCountingPoint: {e}", "FOUT", tabs=1)

def load_fact_countings(csv_path, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df_bron = pd.read_csv(csv_path, sep=';', low_memory=False)

    log_message("Dummy-rijen verwijderen...", "INFO", tabs=1)
    # De dummy-rijen (zonder datum) weggooien voor de feitentabel
    df_fact = df_bron.dropna(subset=['date_registration']).copy()

    if df_fact.empty:
        log_message("Geen meetgegevens gevonden in bestand.", "INFO", tabs=1)
        return

    try:
        log_message("Sleutels ophalen uit DimCountingPoint...", "INFO", tabs=1)
        df_dim = pd.read_sql("SELECT Counting_point_key, counting_point_id FROM DimCountingPoint", engine)
        
        df_fact['id_match'] = df_fact['id'].astype(str).str.strip()
        df_dim['id_db_match'] = df_dim['counting_point_id'].astype(str).str.strip()
        
        # Koppelen aan de juiste primary key uit de database
        df_merged = df_fact.merge(df_dim, left_on='id_match', right_on='id_db_match', how='inner')
        
        # Datum omzetten naar DateKey (INT)
        df_merged['DateKey'] = pd.to_datetime(df_merged['date_registration']).dt.strftime('%Y%m%d').astype(int)
        
        # FIX VOOR DE 7420 FOUT: Zet lege waarden op 0 zodat de som in SQL altijd klopt!
        df_merged['directionINCounts'] = pd.to_numeric(df_merged['directionINCounts'], errors='coerce').fillna(0)
        df_merged['directionOUTCounts'] = pd.to_numeric(df_merged['directionOUTCounts'], errors='coerce').fillna(0)
        df_merged['totalCounts'] = pd.to_numeric(df_merged['totalCounts'], errors='coerce').fillna(0)

        # Kolommen mappen naar DDL FactCountings
        df_merged = df_merged.rename(columns={
            'totalCounts': 'Total_counts', 
            'directionINCounts': 'Direction_in_counts', 
            'directionOUTCounts': 'Direction_out_counts'
        })
        
        target_cols = ['Counting_point_key', 'DateKey', 'Total_counts', 'Direction_in_counts', 'Direction_out_counts']
        
        log_message("Bestaande countings opzoeken in DWH...", "INFO", tabs=1)
        try:
            existing = pd.read_sql("SELECT Counting_point_key, DateKey FROM FactCountings", engine)
            df_merged['comp'] = df_merged['Counting_point_key'].astype(str) + "_" + df_merged['DateKey'].astype(str)
            existing['comp'] = existing['Counting_point_key'].astype(str) + "_" + existing['DateKey'].astype(str)
            df_to_load = df_merged[~df_merged['comp'].isin(existing['comp'])]
        except:
            df_to_load = df_merged

        if not df_to_load.empty:
            log_message("Nieuwe entries", "RESULTAAT", result=len(df_to_load), tabs=1)
            log_message("Schrijven naar FactCountings...", "INFO", tabs=1)
            df_to_load[target_cols].to_sql('FactCountings', engine, if_exists='append', index=False, chunksize=5000)
            log_message("FactCountings geupdatet", "SUCCES", tabs=1)
        else:
            log_message("Geen nieuwe fact-records te laden", "INFO", tabs=1)

    except Exception as e:
        log_message(f"Fout bij laden FactCountings: {e}", "FOUT", tabs=1)