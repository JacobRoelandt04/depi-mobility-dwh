import pandas as pd
from util import log_message

def load_dim_nmbs(csv_path: str, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df = pd.read_csv(csv_path)
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df = df.drop_duplicates()

    try:
        log_message("Bestaande entries in DWH opzoeken...", "INFO", tabs=1)
        df_existing = pd.read_sql_table('DimNMBSStation', engine, columns=['NMBSStationKey'])
        df_merged = df.merge(df_existing, on='NMBSStationKey', how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError as e:
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        df_new = df

    if not df_new.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_new),tabs=1)
        log_message("Schrijven naar DimNMBSStation...", "INFO", tabs=1)
        df_new.to_sql('DimNMBSStation', engine, if_exists='append', index=False)
        log_message("DimNMBSStation geupdatet", "SUCCES", tabs=1)
    else:
        log_message("Geen nieuwe entries", "INFO", tabs=1)


def load_fact_nmbs(csv_path: str, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df = pd.read_csv(csv_path)
    
    # anders problemen met voorlopende nullen
    df['NMBSStationKey'] = df['NMBSStationKey'].astype('int64')
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df = df.drop_duplicates(subset=['NMBSStationKey', 'DateKey', 'TimeKey'])
    
    try:
        log_message("Bestaande entries in DWH opzoeken...", "INFO", tabs=1)
        df_existing = pd.read_sql_table('FactNMBSArrivals', engine, columns=['NMBSStationKey', 'DateKey', 'TimeKey'])
        df_existing['NMBSStationKey'] = df_existing['NMBSStationKey'].astype('int64')
        df_merged = df.merge(df_existing, on=['NMBSStationKey', 'DateKey', 'TimeKey'], how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError as e:
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        df_new = df

    if not df_new.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_new),tabs=1)
        log_message("Schrijven naar FactNMBSArrivals...", "INFO", tabs=1)
        df_new.to_sql('FactNMBSArrivals', engine, if_exists='append', index=False)
        log_message("FactNMBSArrivals geupdatet", "SUCCES", tabs=1)
    else:
        log_message("Geen nieuwe entries", "INFO", tabs=1)
        