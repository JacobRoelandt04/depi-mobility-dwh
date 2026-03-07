import pandas as pd

def fill_DimLocation(engine, df_bron):
    print(' DWH_DimLocation controleren en vullen...')

    # Haal unieke locaties uit je data
    df_locaties = df_bron[['PostalCode', 'Municipality', 'Province']].drop_duplicates().copy()
    
    # Hernoem naar de MariaDB DDL standaard
    df_locaties = df_locaties.rename(columns={'PostalCode': 'Zipcode'})
    df_locaties['Zipcode'] = df_locaties['Zipcode'].astype(str)

    # Anti-join om dubbels te voorkomen op Zipcode
    try:
        bestaande_locaties = pd.read_sql("SELECT Zipcode FROM DWH_DimLocation", engine)
        df_locaties = df_locaties[~df_locaties['Zipcode'].astype(str).isin(bestaande_locaties['Zipcode'].astype(str))]
    except Exception:
        pass

    # Opslaan zonder 'schema' parameter (want dat kent MariaDB niet op de manier van SQL Server)
    if not df_locaties.empty:
        df_locaties.to_sql('DWH_DimLocation', con=engine, if_exists='append', index=False)
        print(f"    {len(df_locaties)} nieuwe locaties toegevoegd!")
    else:
        print("    Alle locaties stonden al in de DWH.")