import pandas as pd

def fill_DimCountingPoint(engine, df_bron):
    print(' DWH_DimCountingPoint controleren en vullen...')

    df_final = df_bron.copy()

    # 1. Kolommen hernoemen exact naar jouw nieuwe MariaDB DDL
    df_final = df_final.rename(columns={
        'id': 'counting_point_id', 
        'customId': 'custom_id', 
        'name': 'counting_point_name',
        'firstData': 'First_data', 
        'latitude': 'Latitude', 
        'longitude': 'Longitude', 
        'granularity': 'Granularity', 
        'directional': 'Directional', 
        'domain_id': 'Domain_id',
        'domain_name': 'Domain_name', 
        'description': 'Description',
        'PostalCode': 'Zipcode' # <-- Dit is je nieuwe Foreign Key!
    })

    # 2. Enkel de kolommen overhouden die in de DDL staan
    kolommen = [
        'counting_point_id', 'custom_id', 'counting_point_name', 'Latitude', 'Longitude', 
        'First_data', 'Granularity', 'Directional', 'Direction_name_in', 'Direction_name_out', 
        'Domain_id', 'Domain_name', 'Description', 'Zipcode'
    ]
    
    # Voeg ontbrekende kolommen toe met None
    for col in kolommen:
        if col not in df_final.columns:
            df_final[col] = None
            
    df_final = df_final[kolommen]

    # 3. Anti-join voor dubbels checken
    try:
        bestaande_palen = pd.read_sql("SELECT counting_point_id FROM DWH_DimCountingPoint", engine)
        df_final = df_final[~df_final['counting_point_id'].astype(str).isin(bestaande_palen['counting_point_id'].astype(str))]
    except Exception:
        pass

    # 4. Datatypes fixen voor MariaDB
    df_final['First_data'] = pd.to_datetime(df_final['First_data'], errors='coerce').dt.tz_localize(None)
    
    # BOOLEAN in MariaDB is eigenlijk een TINYINT (1 of 0)
    df_final['Directional'] = df_final['Directional'].apply(lambda x: 1 if str(x).lower() in ['true', '1', '1.0'] else 0)
    
    # Strings forceren
    df_final['counting_point_id'] = df_final['counting_point_id'].astype(str)
    df_final['Domain_id'] = df_final['Domain_id'].astype(str)
    df_final['Zipcode'] = df_final['Zipcode'].astype(str)

    # 5. Opslaan 
    if not df_final.empty:
        df_final.to_sql('DWH_DimCountingPoint', con=engine, if_exists='append', index=False)
        print(f"    {len(df_final)} nieuwe telpalen (inclusief IN/OUT) toegevoegd aan DWH!")
    else:
        print("    Alle telpalen stonden al in de DWH.")