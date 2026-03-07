import pandas as pd

def fill_DimCountingPoint(engine, df_bron):
    print('  DimCountingPoint controleren en vullen...')

    df_final = df_bron.drop_duplicates(subset=['id']).copy()

    # 1. Koppel de nieuwe LocationKey aan onze data
    db_locaties = pd.read_sql("SELECT LocationKey, Zipcode, Municipality FROM DimLocation", engine)
    df_final['PostalCode'] = df_final['PostalCode'].astype(str)
    db_locaties['Zipcode'] = db_locaties['Zipcode'].astype(str)
    
    # Merge (Vlookup) om de Foreign Key te vinden
    df_final = df_final.merge(db_locaties, left_on=['PostalCode', 'Municipality'], right_on=['Zipcode', 'Municipality'], how='inner')

    # 2. Hernoemen naar nieuwe DDL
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
        'Direction_name_in': 'Direction_name_in',
        'Direction_name_out': 'Direction_name_out'
    })

    # 3. Alleen de kolommen overhouden die in je DDL staan
    kolommen = [
        'counting_point_id', 'custom_id', 'counting_point_name', 'Latitude', 'Longitude', 
        'First_data', 'Granularity', 'Directional', 'Direction_name_in', 'Direction_name_out', 
        'Domain_id', 'Domain_name', 'Description', 'LocationKey'
    ]
    
    for col in kolommen:
        if col not in df_final.columns:
            df_final[col] = None
            
    df_final = df_final[kolommen]

    # 4. Anti-join
    try:
        bestaande_palen = pd.read_sql("SELECT counting_point_id FROM DimCountingPoint", engine)
        df_final = df_final[~df_final['counting_point_id'].astype(str).isin(bestaande_palen['counting_point_id'].astype(str))]
    except Exception:
        pass

    # 5. Fix datatypes
    # In je DDL is First_data nu een pure 'DATE' (zonder tijd erbij)
    df_final['First_data'] = pd.to_datetime(df_final['First_data'], errors='coerce', utc=True).dt.date    
    df_final['Directional'] = df_final['Directional'].apply(lambda x: 1 if str(x).lower() in ['true', '1', '1.0'] else 0)
    df_final['counting_point_id'] = df_final['counting_point_id'].astype(str)

    # 6. Opslaan
    if not df_final.empty:
        df_final.to_sql('DimCountingPoint', con=engine, if_exists='append', index=False)
        print(f"     {len(df_final)} nieuwe telpalen toegevoegd aan DWH!")
    else:
        print("     Alle telpalen stonden al in de DWH.")