import pandas as pd
from util import log_message

def load_dim_location(csv_path: str, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df = pd.read_csv(csv_path, dtype={'Zipcode': str})
    
    df['Zipcode'] = df['Zipcode'].str.strip()
    df['Municipality'] = df['Municipality'].str.strip()
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df = df.drop_duplicates(subset=['LocationKey'])

    try:
        log_message("Bestaande entries in DWH opzoeken...", "INFO", tabs=1)
        existing_keys = pd.read_sql("SELECT LocationKey FROM DimLocation", engine)['LocationKey'].tolist()
    except ValueError as e:
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        existing_keys = []

    df_new = df[~df['LocationKey'].isin(existing_keys)]

    if not df_new.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_new),tabs=1)
        log_message("Schrijven naar DimLocation...", "INFO", tabs=1)
        df_new.to_sql('DimLocation', engine, if_exists='append', index=False, chunksize=1000)
        log_message("DimLocation geupdatet", "SUCCES", tabs=1)
    else:
        log_message("Geen nieuwe entries", "INFO", tabs=1)