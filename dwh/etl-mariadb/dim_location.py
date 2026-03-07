import pandas as pd

def fill_DimLocation(engine, df_bron):
    print('  DimLocation controleren en vullen...')

    df_locaties = df_bron[['PostalCode', 'Municipality', 'Province']].drop_duplicates().copy()
    df_locaties = df_locaties.rename(columns={'PostalCode': 'Zipcode'})
    df_locaties['Zipcode'] = df_locaties['Zipcode'].astype(str)

    # Voeg MainMunicipality toe (leeg, of vul later aan als je dat in je CSV hebt)
    if 'MainMunicipality' not in df_locaties.columns:
        df_locaties['MainMunicipality'] = None

    # Anti-join om dubbels te voorkomen op basis van Zipcode EN Municipality
    try:
        bestaande_locaties = pd.read_sql("SELECT Zipcode, Municipality FROM DimLocation", engine)
        bestaande_locaties['is_bestaand'] = True
        
        df_merged = df_locaties.merge(bestaande_locaties, on=['Zipcode', 'Municipality'], how='left')
        df_locaties = df_merged[df_merged['is_bestaand'].isnull()].drop(columns=['is_bestaand'])
    except Exception:
        pass

    if not df_locaties.empty:
        df_locaties.to_sql('DimLocation', con=engine, if_exists='append', index=False)
        print(f"    {len(df_locaties)} nieuwe locaties toegevoegd!")
    else:
        print("    Alle locaties stonden al in de DWH.")