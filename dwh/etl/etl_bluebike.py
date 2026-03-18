import pandas as pd
from util import log_message

def load_dim_bluebike(csv_path: str, engine):
    df = pd.read_csv(csv_path)
    
    log_message(f"Schrijven naar {csv_path.stem}...", "INFO", tabs=1)
    try:
        df_existing = pd.read_sql_table('DimBlueBikeStation', engine, columns=['BlueBikeStationKey'])
        df_merged = df.merge(df_existing, on='BlueBikeStationKey', how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError:
        df_new = df

    if not df_new.empty:
        df_new.to_sql('DimBlueBikeStation', engine, if_exists='append', index=False)
        
    log_message(f"{csv_path.stem} geupdatet", "SUCCES", tabs=1)


def load_fact_bluebike(csv_path: str, engine):
    df = pd.read_csv(csv_path)
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df = df.drop_duplicates(subset=['BlueBikeStationKey', 'DateKey', 'TimeKey'])
    
    log_message(f"Schrijven naar {csv_path.stem}...", "INFO", tabs=1)
    try:
        df_existing = pd.read_sql_table('FactBlueBikeAvailability', engine, columns=['BlueBikeStationKey', 'DateKey', 'TimeKey'])
        df_merged = df.merge(df_existing, on=['BlueBikeStationKey', 'DateKey', 'TimeKey'], how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError:
        df_new = df

    if not df_new.empty:
        df_new.to_sql('FactBlueBikeAvailability', engine, if_exists='append', index=False)