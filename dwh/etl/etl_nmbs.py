import pandas as pd
from util import log_message

def load_dim_nmbs(csv_path: str, engine):
    df = pd.read_csv(csv_path)
    
    log_message(f"Schrijven naar {csv_path.stem}...", "INFO", tabs=1)
    try:
        df_existing = pd.read_sql_table('DimNMBSStation', engine, columns=['NMBSStationKey'])
        df_merged = df.merge(df_existing, on='NMBSStationKey', how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError:
        df_new = df

    if not df_new.empty:
        df_new.to_sql('DimNMBSStation', engine, if_exists='append', index=False)
        
    log_message(f"{csv_path.stem} geupdatet", "SUCCES", tabs=1)


def load_fact_nmbs(csv_path: str, engine):
    df = pd.read_csv(csv_path)
    
    df['NMBSStationKey'] = df['NMBSStationKey'].astype('int64')
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df = df.drop_duplicates(subset=['NMBSStationKey', 'DateKey', 'TimeKey'])
    
    log_message(f"Schrijven naar {csv_path.stem}...", "INFO", tabs=1)
    try:
        df_existing = pd.read_sql_table('FactNMBSArrivals', engine, columns=['NMBSStationKey', 'DateKey', 'TimeKey'])
        
        df_existing['NMBSStationKey'] = df_existing['NMBSStationKey'].astype('int64')
        
        df_merged = df.merge(df_existing, on=['NMBSStationKey', 'DateKey', 'TimeKey'], how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError:
        df_new = df

    if not df_new.empty:
        df_new.to_sql('FactNMBSArrivals', engine, if_exists='append', index=False)
        
    log_message(f"{csv_path.stem} geupdatet", "SUCCES", tabs=1)