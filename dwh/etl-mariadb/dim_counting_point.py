import pandas as pd

def fill_DimCountingPoint(engine, df_bron):
    print('   DimCountingPoint vullen met verrijkte locatienamen...')

    # 1. Unieke telpalen isoleren (op basis van id)
    df_final = df_bron.drop_duplicates(subset=['id']).copy()

    # 2. Foreign Key ophalen uit DimLocation
    db_locaties = pd.read_sql("SELECT LocationKey, Zipcode, Municipality FROM DimLocation", engine)
    
    # Zorg dat types matchen voor de merge
    df_final['PostalCode'] = df_final['PostalCode'].astype(str)
    db_locaties['Zipcode'] = db_locaties['Zipcode'].astype(str)
    
    df_final = df_final.merge(db_locaties, left_on=['PostalCode', 'Municipality'], right_on=['Zipcode', 'Municipality'], how='inner')

    # 3. Hernoemen naar database kolommen
    # Omdat je v4 CSV nu 'directionNameIN/OUT' heeft met de mooie namen, mappen we die hier direct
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
        'directionNameIN': 'Direction_name_in', # Hier komen nu de "rich. ..." namen in
        'directionNameOUT': 'Direction_name_out'
    })

    # 4. Alleen de noodzakelijke kolommen filteren
    kolommen = [
        'counting_point_id', 'custom_id', 'counting_point_name', 'Latitude', 'Longitude', 
        'First_data', 'Granularity', 'Directional', 'Direction_name_in', 'Direction_name_out', 
        'Domain_id', 'Domain_name', 'Description', 'LocationKey'
    ]
    df_final = df_final[kolommen]

    # 5. Voorkom dubbele records (Anti-join)
    try:
        bestaande_ids = pd.read_sql("SELECT counting_point_id FROM DimCountingPoint", engine)['counting_point_id'].tolist()
        df_final = df_final[~df_final['counting_point_id'].astype(str).isin(bestaande_ids)]
    except:
        pass

    # 6. Data types opschonen voor MariaDB
    # Voeg utc=True toe om de 'mixed timezones' fout te voorkomen
    df_final['First_data'] = pd.to_datetime(df_final['First_data'], errors='coerce', utc=True).dt.date
    
    df_final['First_data'] = pd.to_datetime(df_final['First_data'], errors='coerce').dt.date
    df_final['Directional'] = df_final['Directional'].apply(lambda x: 1 if str(x).lower() in ['true', '1'] else 0)

    # 7. Opslaan
    if not df_final.empty:
        df_final.to_sql('DimCountingPoint', con=engine, if_exists='append', index=False)
        print(f"     {len(df_final)} telpalen met verrijkte richtingen toegevoegd!")
    else:
        print("     Geen nieuwe telpalen om toe te voegen.")