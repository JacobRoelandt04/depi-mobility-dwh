import pandas as pd

def fill_DimCountingPoint(engine, df_bron):
    print(' DimCountingPoint controleren en vullen...')

    # 1. Haal alle locaties uit DWH
    db_locaties = pd.read_sql("SELECT LocationKey, PostalCode, Municipality FROM DWH.DimLocation", engine)
    df_bron['PostalCode'] = df_bron['PostalCode'].astype(str)
    db_locaties['PostalCode'] = db_locaties['PostalCode'].astype(str)

    # 2. Merge voor de LocationKey (dit is de Foreign Key!)
    df_final = df_bron.merge(db_locaties, on=['PostalCode', 'Municipality'], how='inner')

    # 3. Kolommen hernoemen naar Database standaard
    df_final = df_final.rename(columns={
        'id': 'counting_point_id', 'customId': 'custom_id', 'name': 'counting_point_name',
        'firstData': 'First_data', 'latitude': 'Latitude', 'longitude': 'Longitude', 
        'granularity': 'Granularity', 'directional': 'Directional', 'domain_id': 'Domain_id',
        'domain_name': 'Domain_name', 'description': 'Description'
    })

    # Zorg dat de kolommen in de juiste volgorde staan
    kolommen = [
        'counting_point_id', 'custom_id', 'counting_point_name', 'Latitude', 'Longitude', 
        'First_data', 'Granularity', 'Directional', 'Direction_name_in', 'Direction_name_out', 
        'Domain_id', 'Domain_name', 'Description', 'LocationKey'
    ]
    df_final = df_final[kolommen]

    # 4. Anti-join voor dubbels in DWH
    try:
        bestaande_palen = pd.read_sql("SELECT counting_point_id FROM DWH.DimCountingPoint", engine)
        df_final = df_final[~df_final['counting_point_id'].astype(str).isin(bestaande_palen['counting_point_id'].astype(str))]
    except Exception:
        pass

    # 5. Finale format voor SQL Server (nu zonder PyODBC errors!)
    df_final['First_data'] = pd.to_datetime(df_final['First_data'], utc=True, errors='coerce').dt.tz_convert(None)    
    # 1.0 of 0.0 werkt altijd perfect voor een BIT kolom
    df_final['Directional'] = df_final['Directional'].apply(lambda x: 1.0 if str(x).lower() in ['true', '1'] else 0.0)
    
    df_final['counting_point_id'] = df_final['counting_point_id'].astype(str)
    df_final['Domain_id'] = df_final['Domain_id'].astype(str)
    
    # LocationKey naar float dwingen
    df_final['LocationKey'] = df_final['LocationKey'].astype(float)

    # 6. Opslaan
    if not df_final.empty:
        df_final.to_sql('DimCountingPoint', con=engine, schema='DWH', if_exists='append', index=False)
        print(f"    {len(df_final)} nieuwe telpalen (inclusief IN/OUT) toegevoegd aan DWH!")
    else:
        print("    Alle telpalen stonden al in de DWH.")