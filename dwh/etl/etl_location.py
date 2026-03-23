import pandas as pd
from util import log_message

def load_dim_location(csv_path: str, engine):
    # .name pakt de bestandsnaam van het pad (bv. 'DimLocation.csv')
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    
    # dtype={'Zipcode': str} dwingt pandas om postcodes als tekst te zien. 
    # Dit voorkomt dat postcode 0900 verandert in het getal 900.
    df = pd.read_csv(csv_path, dtype={'Zipcode': str})
    
    # .str.strip() verwijdert onzichtbare spaties aan het begin of eind. 
    # Spaties zijn de grootste vijand bij het koppelen (mergen) van data!
    df['Zipcode'] = df['Zipcode'].str.strip()
    df['Municipality'] = df['Municipality'].str.strip()
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    # drop_duplicates zorgt dat elke LocationKey maar één keer voorkomt.
    # Dit is cruciaal voor een Dimensietabel (Primary Key integriteit).
    df = df.drop_duplicates(subset=['LocationKey'])

    try:
        log_message("Bestaande entries in DWH opzoeken...", "INFO", tabs=1)
        # We halen alle bestaande keys op uit de database.
        # .tolist() zet de kolom om naar een simpele lijst met waarden.
        existing_keys = pd.read_sql("SELECT LocationKey FROM DimLocation", engine)['LocationKey'].tolist()
    except ValueError as e:
        # Als de tabel nog niet bestaat (eerste run), vangen we de fout op en maken een lege lijst.
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        existing_keys = []

    # --- UITLEG VAN HET ~ EN .isin() ---
    # df['LocationKey'].isin(existing_keys) geeft 'True' voor keys die al in de DB staan.
    # Het ~ teken draait dit om (NOT). 
    # Dus: "Hou alleen de rijen die NIET in de database staan".
    df_new = df[~df['LocationKey'].isin(existing_keys)]

    # .empty checkt of er daadwerkelijk nieuwe rijen zijn om toe te voegen.
    if not df_new.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_new), tabs=1)
        log_message("Schrijven naar DimLocation...", "INFO", tabs=1)
        
        # to_sql voert de INSERT uit.
        # chunksize=1000 stuurt de data in porties van 1000 rijen naar SQL.
        # index=False voorkomt dat pandas de rij-index als extra kolom probeert te uploaden.
        df_new.to_sql('DimLocation', engine, if_exists='append', index=False, chunksize=1000)
        log_message("DimLocation geupdatet", "SUCCES", tabs=1)
    else:
        # Als alles al in de DB stond, doen we niets (bespaart tijd en resources).
        log_message("Geen nieuwe entries", "INFO", tabs=1)