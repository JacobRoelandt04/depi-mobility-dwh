import pandas as pd
from util import log_message

import pandas as pd
from util import log_message

def load_dim_counting_point(csv_path, engine):
    # .name pakt de filenaam; handig voor de logging
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    
    # Inlezen van de CSV. sep=';' omdat we met puntkomma's werken
    df_bron = pd.read_csv(csv_path, sep=';', low_memory=False)
    
    # --- AANPASSINGSTIP: Wil de leerkracht minder palen? Filter dan hier op provincie! ---
    # Voorbeeld: df_bron = df_bron[df_bron['Province'] == 'Limburg']
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    # subset=['id'] zorgt dat elke fysieke paal (id) maar één keer in onze dimensie komt
    df_dim = df_bron.drop_duplicates(subset=['id']).copy()

    try:
        log_message("LocationKeys uit DimLocation halen...", "INFO", tabs=1)
        # We halen de tabel DimLocation op om de Surrogate Key (LocationKey) te bemachtigen
        db_locs = pd.read_sql("SELECT LocationKey, Zipcode, Municipality FROM DimLocation", engine)
        
        # .astype(str) zet types om; .str.strip() haalt onzichtbare spaties weg
        # .str.replace('.0', '') fixt de bekende Excel-fout waarbij postcodes decimalen worden
        df_dim['PostalCode'] = df_dim['PostalCode'].astype(str).str.replace('.0', '', regex=False).str.strip()
        db_locs['Zipcode'] = db_locs['Zipcode'].astype(str).str.replace('.0', '', regex=False).str.strip()
        
        # .str.lower() zorgt dat 'Gent' en 'GENT' hetzelfde worden behandeld (case-insensitive matching)
        df_dim['M_match'] = df_dim['Municipality'].astype(str).str.lower().str.strip()
        db_locs['M_match'] = db_locs['Municipality'].astype(str).str.lower().str.strip()

        # merge is de Python-versie van een SQL JOIN. how='inner' betekent: gooi weg wat we niet kunnen matchen
        df_final = df_dim.merge(db_locs, left_on=['PostalCode', 'M_match'], right_on=['Zipcode', 'M_match'], how='inner')

        # .rename zet de namen van de CSV-header om naar de namen die we in onze SQL DDL hebben gekozen
        df_final = df_final.rename(columns={
            'id': 'counting_point_id', 'customId': 'custom_id', 'name': 'counting_point_name',
            'latitude': 'Latitude', 'longitude': 'Longitude', 'granularity': 'Granularity',
            'directionNameIN': 'Direction_name_in', 'directionNameOUT': 'Direction_name_out',
            'domain_id': 'Domain_id', 'domain_name': 'Domain_name', 'description': 'Description'
        })
        
        # to_datetime zet tekst om naar datum; utc=True lost de 'Mixed timezones' crash op
        # .dt.strftime('%Y-%m-%d') formatteert het naar het SQL-vriendelijke formaat
        df_final['First_data'] = pd.to_datetime(df_final['firstData'], errors='coerce', utc=True).dt.strftime('%Y-%m-%d')

        # lambda is een korte functie: we zetten 'true/false' om naar 1 of 0 voor de BIT-kolom in SQL
        df_final['Directional'] = df_final['directional'].apply(lambda x: 1 if str(x).lower() in ['true', '1', 'yes'] else 0)

        # De target_cols lijst bepaalt de volgorde en selectie voor de SQL INSERT
        target_cols = [
            'counting_point_id', 'custom_id', 'counting_point_name', 'Latitude', 'Longitude', 
            'First_data', 'Granularity', 'Directional', 'Direction_name_in', 'Direction_name_out', 
            'Domain_id', 'Domain_name', 'Description', 'LocationKey'
        ]

        log_message("Bestaande entries opzoeken in DWH...", "INFO", tabs=1)
        # Incremental Load: we halen bestaande ID's op om dubbele data te voorkomen
        existing = pd.read_sql("SELECT counting_point_id FROM DimCountingPoint", engine)['counting_point_id'].astype(str).tolist()
        
        # HET ~ TEKEN: Dit is de 'NOT' operator. We laden rijen die NIET in 'existing' staan
        df_to_load = df_final[~df_final['counting_point_id'].astype(str).isin(existing)]
        
        if not df_to_load.empty:
            log_message("Nieuwe entries", "RESULTAAT", result=len(df_to_load), tabs=1)
            # to_sql doet de fysieke INSERT. index=False voorkomt een extra onnodige kolom in SQL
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
    # dropna verwijdert de rijen zonder datum (onze 356 palen zonder data)
    # De Fact-tabel mag alleen records met echte cijfers bevatten
    df_fact = df_bron.dropna(subset=['date_registration']).copy()

    if df_fact.empty:
        log_message("Geen meetgegevens gevonden in bestand.", "INFO", tabs=1)
        return

    try:
        log_message("Sleutels ophalen uit DimCountingPoint...", "INFO", tabs=1)
        # We halen de Surrogate Key (Counting_point_key) op uit de database
        df_dim = pd.read_sql("SELECT Counting_point_key, counting_point_id FROM DimCountingPoint", engine)
        
        # We maken matching ID's aan (zonder spaties) voor een perfecte merge
        df_fact['id_match'] = df_fact['id'].astype(str).str.strip()
        df_dim['id_db_match'] = df_dim['counting_point_id'].astype(str).str.strip()
        
        # Merge de metingen met de dimensietabel om de Foreign Key (Counting_point_key) te krijgen
        df_merged = df_fact.merge(df_dim, left_on='id_match', right_on='id_db_match', how='inner')
        
        # We zetten '2025-03-22' om naar de INT 20250322 voor onze DateKey
        df_merged['DateKey'] = pd.to_datetime(df_merged['date_registration']).dt.strftime('%Y%m%d').astype(int)
        
        # --- DE 7420 FOUT FIX (Data Integriteit) ---
        # to_numeric met errors='coerce' maakt van tekst een NaN (Not a Number)
        # .fillna(0) maakt van die NaN een 0. Dit zorgt dat de som in SQL (In + Uit = Totaal) klopt
        df_merged['directionINCounts'] = pd.to_numeric(df_merged['directionINCounts'], errors='coerce').fillna(0)
        df_merged['directionOUTCounts'] = pd.to_numeric(df_merged['directionOUTCounts'], errors='coerce').fillna(0)
        df_merged['totalCounts'] = pd.to_numeric(df_merged['totalCounts'], errors='coerce').fillna(0)

        # Hernoemen naar de namen in de Fact-tabel
        df_merged = df_merged.rename(columns={
            'totalCounts': 'Total_counts', 
            'directionINCounts': 'Direction_in_counts', 
            'directionOUTCounts': 'Direction_out_counts'
        })
        
        target_cols = ['Counting_point_key', 'DateKey', 'Total_counts', 'Direction_in_counts', 'Direction_out_counts']
        
        log_message("Bestaande countings opzoeken in DWH...", "INFO", tabs=1)
        # We voorkomen dubbele data door een 'composite key' (ID + Datum) te checken
        try:
            existing = pd.read_sql("SELECT Counting_point_key, DateKey FROM FactCountings", engine)
            df_merged['comp'] = df_merged['Counting_point_key'].astype(str) + "_" + df_merged['DateKey'].astype(str)
            existing['comp'] = existing['Counting_point_key'].astype(str) + "_" + existing['DateKey'].astype(str)
            
            # Alleen rijen laden die NIET (~) al in de database staan
            df_to_load = df_merged[~df_merged['comp'].isin(existing['comp'])]
        except:
            df_to_load = df_merged

        if not df_to_load.empty:
            log_message("Nieuwe entries", "RESULTAAT", result=len(df_to_load), tabs=1)
            log_message("Schrijven naar FactCountings...", "INFO", tabs=1)
            # chunksize=5000 is cruciaal voor performance: het stuurt de data in blokjes naar SQL
            df_to_load[target_cols].to_sql('FactCountings', engine, if_exists='append', index=False, chunksize=5000)
            log_message("FactCountings geupdatet", "SUCCES", tabs=1)
    except Exception as e:
        log_message(f"Fout bij laden FactCountings: {e}", "FOUT", tabs=1)