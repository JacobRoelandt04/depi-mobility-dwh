import pandas as pd
from util import log_message

def load_dim_location(csv_path: str, engine):
    """
    Laadt DimLocation in de DWH met Pandas filtering (geen complexe SQL Merge).
    """
    # 1. Inlezen van de CSV
    # We zorgen dat Zipcode als string wordt ingelezen om voorloopnullen (0612) te behouden
    df = pd.read_csv(csv_path, dtype={'Zipcode': str})
    
    # Kolommen opschonen (spaties verwijderen)
    df['Zipcode'] = df['Zipcode'].str.strip()
    df['Municipality'] = df['Municipality'].str.strip()
    
    # Dubbelen in de bron-CSV verwijderen op basis van de Primary Key
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df = df.drop_duplicates(subset=['LocationKey'])

    # 2. Checken wat er al in de database staat
    # We halen alleen de LocationKeys op om te vergelijken
    log_message("LocationKey entries opzoeken in DWH...", "INFO", tabs=1)
    try:
        existing_keys = pd.read_sql("SELECT LocationKey FROM DimLocation", engine)['LocationKey'].tolist()
    except Exception:
        # Als de tabel nog niet bestaat of leeg is
        existing_keys = []

    # 3. Alleen de rijen overhouden die nog NIET in de database staan
    # Dit is de 'Pandas-way' om dubbele PK errors te voorkomen
    df_new = df[~df['LocationKey'].isin(existing_keys)]
    log_message(f"Nieuwe entries: {len(df_new)}", "RESULTAAT", tabs=1)

    # 4. Wegschrijven naar de database
    log_message(f"Schrijven naar {csv_path.stem}...", "INFO", tabs=1)
    if not df_new.empty:
        # We gebruiken 'append' omdat we de bestaande data willen laten staan
        df_new.to_sql('DimLocation', engine, if_exists='append', index=False, chunksize=1000)
    log_message(f"{csv_path.stem} geupdatet", "SUCCES", tabs=1)