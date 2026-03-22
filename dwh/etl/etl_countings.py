import pandas as pd
from util import log_message

def load_dim_counting_point(csv_path, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df_bron = pd.read_csv(csv_path, sep=';', low_memory=False)
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df_final = df_bron.drop_duplicates(subset=['id']).copy()

    try:
        log_message("LocationKeys uit DimLocation halen...", "INFO", tabs=1)
        # HIER IS DE FIX 1: We halen enkel LocationKey en Zipcode op (Municipality negeren we voor de join)
        db_locs = pd.read_sql("SELECT LocationKey, Zipcode FROM DimLocation", engine)
    except ValueError as e:
        log_message(f"Kon LocationKey niet uit DimLocation halen: {e}", "FOUT", tabs=1)
        return
    
    # Zorg dat postcodes puur tekst/getallen zijn zonder rare komma's
    df_final['PostalCode'] = df_final['PostalCode'].astype(str).str.strip().str.replace('.0', '', regex=False)
    db_locs['Zipcode'] = db_locs['Zipcode'].astype(str).str.strip().str.replace('.0', '', regex=False)

    # HIER IS DE FIX 2: Zorg dat elke postcode maar 1 keer voorkomt in de database lookup (voorkomt dubbele merges)
    db_locs = db_locs.drop_duplicates(subset=['Zipcode'])

    # HIER IS DE FIX 3: Join ENKEL op postcode. Zo raak je door spelfouten in de gemeentenaam nóóit meer 53 palen kwijt!
    df_final = df_final.merge(db_locs, left_on='PostalCode', right_on='Zipcode', how='inner')

    df_final['First_data'] = pd.to_datetime(df_final['firstData'], errors='coerce', utc=True).dt.strftime('%Y-%m-%d')
    df_final['Directional'] = df_final['directional'].apply(lambda x: 1 if str(x).lower() in ['true', '1', 'yes'] else 0)
    
    df_final = df_final.rename(columns={
        'id': 'counting_point_id', 
        'customId': 'custom_id', 
        'name': 'counting_point_name',
        'latitude': 'Latitude', 
        'longitude': 'Longitude', 
        'granularity': 'Granularity',
        'domain_id': 'Domain_id', 
        'domain_name': 'Domain_name', 
        'description': 'Description',
        'directionNameIN': 'Direction_name_in', 
        'directionNameOUT': 'Direction_name_out'
    })

    target_columns = [
        'counting_point_id', 'custom_id', 'counting_point_name', 'Latitude', 'Longitude', 
        'First_data', 'Granularity', 'Directional', 'Direction_name_in', 'Direction_name_out', 
        'Domain_id', 'Domain_name', 'Description', 'LocationKey'
    ]

    try:
        log_message("Bestaande entries opzoeken in DWH...", "INFO", tabs=1)
        existing = pd.read_sql("SELECT counting_point_id FROM DimCountingPoint", engine)['counting_point_id'].astype(str).tolist()
        df_to_load = df_final[~df_final['counting_point_id'].astype(str).isin(existing)]
    except ValueError as e:
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        df_to_load = df_final

    if not df_to_load.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_to_load),tabs=1)
        log_message("Schrijven naar DimCountingPoint...", "INFO", tabs=1)
        df_to_load[target_columns].to_sql('DimCountingPoint', engine, if_exists='append', index=False)
        log_message("DimCountingPoint geupdatet", "SUCCES", tabs=1)
    else:
        log_message("Geen nieuwe entries", "INFO", tabs=1)