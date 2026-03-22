import pandas as pd
from util import log_message

def load_dim_bluebike(csv_path: str, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df = pd.read_csv(csv_path)
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df = df.drop_duplicates()

    try:
        log_message("Bestaande entries in DWH opzoeken...", "INFO", tabs=1)
        df_existing = pd.read_sql_table('DimBlueBikeStation', engine, columns=['BlueBikeStationKey'])
        df_merged = df.merge(df_existing, on='BlueBikeStationKey', how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError as e:
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        df_new = df

    if not df_new.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_new),tabs=1)
        log_message("Schrijven naar DimBlueBikeStation...", "INFO", tabs=1)
        df_new.to_sql('DimBlueBikeStation', engine, if_exists='append', index=False)
        log_message("DimBlueBikeStation geupdatet", "SUCCES", tabs=1)
    else:
        log_message("Geen nieuwe entries", "INFO", tabs=1)


# def load_fact_bluebike(csv_path: str, engine):
#     log_message(f"{csv_path.name}...", "LADEN", tabs=1)
#     df = pd.read_csv(csv_path)
    
#     log_message("Duplicaten voorkomen...", "INFO", tabs=1)
#     df = df.drop_duplicates(subset=['BlueBikeStationKey', 'DateKey', 'TimeKey'])
    
#     try:
#         log_message("Bestaande entries in DWH opzoeken...", "INFO", tabs=1)
#         df_existing = pd.read_sql_table('FactBlueBikeAvailability', engine, columns=['BlueBikeStationKey', 'DateKey', 'TimeKey'])
#         df_merged = df.merge(df_existing, on=['BlueBikeStationKey', 'DateKey', 'TimeKey'], how='left', indicator=True)
#         df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
#     except ValueError as e:
#         log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
#         df_new = df

#     if not df_new.empty:
#         log_message("Nieuwe entries", "RESULTAAT", result=len(df_new),tabs=1)
#         log_message("Schrijven naar FactBlueBikeAvailability...", "INFO", tabs=1)
#         df_new.to_sql('FactBlueBikeAvailability', engine, if_exists='append', index=False)
#         log_message("FactBlueBikeAvailability geupdatet", "SUCCES", tabs=1)
#     else:
#         log_message("Geen nieuwe entries", "INFO", tabs=1)


def load_fact_bluebike(csv_path: str, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df = pd.read_csv(csv_path)
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df = df.drop_duplicates(subset=['BlueBikeStationKey', 'DateKey', 'TimeKey'])
    
    try:
        # --- DIT IS DE CRUCIALE STAP TEGEN DE ERROR ---
        log_message("Geldige stations verifiëren in DWH...", "INFO", tabs=1)
        # We halen de lijst met stations op die ECHT in de database staan
        df_stations_in_db = pd.read_sql("SELECT BlueBikeStationKey FROM DimBlueBikeStation", engine)
        
        # We houden alleen de rijen over waarvan de stationKey in de DB staat
        df = df.merge(df_stations_in_db, on='BlueBikeStationKey', how='inner')
        # ----------------------------------------------

        log_message("Bestaande entries in DWH opzoeken...", "INFO", tabs=1)
        # We checken op stations, datum én tijd
        df_existing = pd.read_sql("SELECT BlueBikeStationKey, DateKey, TimeKey FROM FactBlueBikeAvailability", engine)
        
        # Vergelijken om alleen nieuwe data over te houden
        df_merged = df.merge(df_existing, on=['BlueBikeStationKey', 'DateKey', 'TimeKey'], how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
        
    except Exception as e:
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        df_new = df

    if not df_new.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_new), tabs=1)
        log_message("Schrijven naar FactBlueBikeAvailability...", "INFO", tabs=1)
        df_new.to_sql('FactBlueBikeAvailability', engine, if_exists='append', index=False, chunksize=5000)
        log_message("FactBlueBikeAvailability geupdatet", "SUCCES", tabs=1)
    else:
        log_message("Geen nieuwe entries", "INFO", tabs=1)