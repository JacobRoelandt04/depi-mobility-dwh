import pandas as pd

def fill_DimLocation(engine, df_bron):
    print(' Locaties controleren en/of updaten...')

    # Zorg dat de kolommen bestaan, anders tijdelijk 'ONBEKEND'
    kolommen = ['PostalCode', 'Municipality', 'MainMunicipality', 'Province']
    for col in kolommen:
        if col not in df_bron.columns:
            df_bron[col] = 'ONBEKEND'

    # Unieke locaties uit meegegeven dataframe pakken
    df_loc = df_bron[kolommen].drop_duplicates()
    df_loc['PostalCode'] = df_loc['PostalCode'].astype(str)

    # Check welke locaties al in DB zitten
    try:
        bestaande_locs = pd.read_sql("SELECT PostalCode, Municipality FROM DWH.DimLocation", engine)
        bestaande_locs['PostalCode'] = bestaande_locs['PostalCode'].astype(str)

        df_nieuw_loc = df_loc.merge(bestaande_locs, on=['PostalCode', 'Municipality'], how='left', indicator=True)
        df_nieuw_loc = df_nieuw_loc[df_nieuw_loc['_merge'] == 'left_only'].drop(columns=['_merge'])
    except Exception:
        df_nieuw_loc = df_loc

    if not df_nieuw_loc.empty:
        df_nieuw_loc.to_sql('DimLocation', con=engine, schema='DWH', if_exists='append', index=False)
        print(f"    {len(df_nieuw_loc)} nieuwe locaties toegevoegd aan DimLocation!")
    else:
        print('    Geen nieuwe locaties gevonden.')