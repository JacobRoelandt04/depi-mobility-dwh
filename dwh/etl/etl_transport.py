import pandas as pd
from util import log_message

def load_dim_transport(file_path, engine):
    df = pd.read_csv(file_path, sep=';', header=0, names=['name', 'CO2perKm'])
    
    log_message("Controleren op bestaande transportmiddelen...", "INFO", tabs=1)
    
    try:
        df_existing = pd.read_sql_table('DimTransport', engine, columns=['name'])
        
        df_merged = df.merge(df_existing, on='name', how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError:
        df_new = df

    if df_new.empty:
        log_message("Geen nieuwe transportmiddelen om toe te voegen.", "WAARSCHUWING", tabs=1)
        return

    log_message(f"{len(df_new)} nieuwe records schrijven naar DimTransport...", "INFO", tabs=1)
    
    df_new.to_sql('DimTransport', engine, if_exists='append', index=False)
        
    log_message("DimTransport succesvol geüpdatet", "SUCCES", tabs=1)