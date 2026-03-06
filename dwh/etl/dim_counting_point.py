import os
import glob
import pandas as pd

def fill_DimCountingPoint(engine, df_bron, teldata_map=None):
    print(' DimCountingPoint controleren en vullen...')

    # 1. Haal alle locaties (met nieuwe FK) uit DWH
    db_locaties = pd.read_sql("SELECT LocationKey, PostalCode, Municipality FROM DWH.DimLocation", engine)

    # Zorg dat postcodes strings zijn voor een goede match
    df_bron['PostalCode'] = df_bron['PostalCode'].astype(str)
    db_locaties['PostalCode'] = db_locaties['PostalCode'].astype(str)

    # Vlookup: LocationKey plakken aan telpalen
    df_palen = df_bron.merge(db_locaties, on=['PostalCode', 'Municipality'], how='inner')

    # ==========================================
    # 2. RICHTINGEN RAZENDSNEL UIT DE MAP HALEN!
    # ==========================================
    df_richtingen = pd.DataFrame()

    if teldata_map and os.path.exists(teldata_map):
        print(f"    Scannen van {teldata_map} voor IN/OUT richtingen...")
        alle_bestanden = glob.glob(os.path.join(teldata_map, "data_paal_*.csv"))
        
        richtingen_data = []
        for bestand in alle_bestanden:
            # Haal ID uit de bestandsnaam
            paal_id = os.path.basename(bestand).replace("data_paal_", "").replace(".csv", "")
            try:
                # Lees ENKEL de eerste rij (nrows=1). Super snel!
                df_temp = pd.read_csv(bestand, sep=",", nrows=1)
                if not df_temp.empty:
                    richtingen_data.append({
                        'counting_point_id_str': str(paal_id), 
                        'directionNameIN': df_temp.get('directionNameIN', pd.Series([None])).iloc[0], 
                        'directionNameOUT': df_temp.get('directionNameOUT', pd.Series([None])).iloc[0]
                    })
            except Exception:
                pass
        
        if richtingen_data:
            df_richtingen = pd.DataFrame(richtingen_data)

    # ==========================================
    # 3. MERGEN VAN DE RICHTINGEN AAN DE TELPALEN
    # ==========================================
    if not df_richtingen.empty:
        # Zorg dat de ID's hetzelfde datatype zijn (string) voor de VLOOKUP
        df_palen['id_str'] = df_palen['id'].astype(str)
        df_palen = df_palen.merge(df_richtingen, left_on='id_str', right_on='counting_point_id_str', how='left')
        
        df_palen['Direction_name_in'] = df_palen['directionNameIN']
        df_palen['Direction_name_out'] = df_palen['directionNameOUT']
    else:
        df_palen['Direction_name_in'] = None
        df_palen['Direction_name_out'] = None

    # 4. Hernoem kolommen naar de database standaard:
    df_palen = df_palen.rename(columns={
        'id': 'counting_point_id', 'customId': 'custom_id', 'name': 'counting_point_name',
        'firstData': 'First_data', 'latitude': 'Latitude', 'longitude': 'Longitude', 
        'granularity': 'Granularity', 'directional': 'Directional', 'domain_id': 'Domain_id',
        'domain_name': 'Domain_name', 'description': 'Description'
    })

    kolommen_voor_sql = [
        'counting_point_id', 'custom_id', 'counting_point_name', 'Latitude', 'Longitude', 
        'First_data', 'Granularity', 'Directional', 'Direction_name_in', 'Direction_name_out', 
        'Domain_id', 'Domain_name', 'Description', 'LocationKey'
    ]

    for col in kolommen_voor_sql:
        if col not in df_palen.columns:
            df_palen[col] = None

    df_final = df_palen[kolommen_voor_sql].copy()

    # 5. Check dubbels in de Database:
    try:
        bestaande_palen = pd.read_sql("SELECT counting_point_id FROM DWH.DimCountingPoint", engine)
        df_final = df_final[~df_final['counting_point_id'].astype(str).isin(bestaande_palen['counting_point_id'].astype(str))]
    except Exception:
        pass

    # ==========================================
    # 6. KOGELVRIJE DATATYPE FIX VOOR SQL SERVER
    # ==========================================
    
    # Datum fixen
    df_final['First_data'] = pd.to_datetime(df_final['First_data'], utc=True, errors='coerce').dt.tz_convert(None)

    # Zorg dat LocationKey een zuivere Python integer is (geen numpy int64)
    if 'LocationKey' in df_final.columns:
        df_final['LocationKey'] = df_final['LocationKey'].apply(lambda x: int(x) if pd.notna(x) else None)
        
    # Domain_id is in jouw database een VARCHAR(50), dus we maken er keihard een string van
    if 'Domain_id' in df_final.columns:
        df_final['Domain_id'] = df_final['Domain_id'].apply(lambda x: str(int(x)) if pd.notna(x) else None)
        
    # ID is ook een VARCHAR(50)
    if 'counting_point_id' in df_final.columns:
        df_final['counting_point_id'] = df_final['counting_point_id'].astype(str)
        
    # Directional is een BIT (True/False of 1/0)
    if 'Directional' in df_final.columns:
        df_final['Directional'] = df_final['Directional'].apply(lambda x: True if str(x).lower() in ['true', '1'] else False)

    # ==========================================
    # 7. OPSLAAN IN DATABASE
    # ==========================================
    if not df_final.empty:
        df_final.to_sql('DimCountingPoint', con=engine, schema='DWH', if_exists='append', index=False)
        print(f"     {len(df_final)} nieuwe telpalen toegevoegd (met richting-namen)!")
    else:
        print("    Alle telpalen stonden al in de DWH.")