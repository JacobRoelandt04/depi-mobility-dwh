import pandas as pd
from sqlalchemy import text

def load_dim_location(csv_path: str, engine):
    """
    Laadt DimLocation in de DWH met Pandas filtering (geen complexe SQL Merge).
    """
    print(f"Loading DimLocation from {csv_path}...")
    
    # 1. Inlezen van de CSV
    # We zorgen dat Zipcode als string wordt ingelezen om voorloopnullen (0612) te behouden
    df = pd.read_csv(csv_path, dtype={'Zipcode': str})
    
    # Kolommen opschonen (spaties verwijderen)
    df['Zipcode'] = df['Zipcode'].str.strip()
    df['Municipality'] = df['Municipality'].str.strip()
    
    # Dubbelen in de bron-CSV verwijderen op basis van de Primary Key
    df = df.drop_duplicates(subset=['LocationKey'])

    # 2. Checken wat er al in de database staat
    # We halen alleen de LocationKeys op om te vergelijken
    try:
        existing_keys = pd.read_sql("SELECT LocationKey FROM DimLocation", engine)['LocationKey'].tolist()
    except Exception:
        # Als de tabel nog niet bestaat of leeg is
        existing_keys = []

    # 3. Alleen de rijen overhouden die nog NIET in de database staan
    # Dit is de 'Pandas-way' om dubbele PK errors te voorkomen
    df_new = df[~df['LocationKey'].isin(existing_keys)]

    # 4. Wegschrijven naar de database
    if not df_new.empty:
        # We gebruiken 'append' omdat we de bestaande data willen laten staan
        df_new.to_sql('DimLocation', engine, if_exists='append', index=False, chunksize=1000)
        print(f"   Succes! {len(df_new)} nieuwe locaties toegevoegd aan DimLocation.")
    else:
        print("   DimLocation was al up-to-date. Geen nieuwe locaties toegevoegd.")