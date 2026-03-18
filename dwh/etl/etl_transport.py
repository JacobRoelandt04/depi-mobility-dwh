import pandas as pd
from util import log_message

def load_dim_transport(file_path, engine):
    log_message(f"{file_path.name}...", "LADEN", tabs=1)
    df = pd.read_csv(file_path, sep=';', header=0, names=['name', 'CO2perKm'])
    
    try:
        log_message("Bestaande entries in DWH opzoeken...", "INFO", tabs=1)
        df_existing = pd.read_sql_table('DimTransport', engine, columns=['name'])
        
        df_merged = df.merge(df_existing, on='name', how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError as e:
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        df_new = df

    if not df_new.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_new),tabs=1)
        log_message("Schrijven naar DimTransport...", "INFO", tabs=1)
        df_new.to_sql('DimTransport', engine, if_exists='append', index=False)
        log_message("DimTransport geupdatet", "SUCCES", tabs=1)
    else:
        log_message("Geen nieuwe entries", "INFO", tabs=1)
        return