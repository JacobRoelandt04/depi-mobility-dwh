import requests
import csv
import time
import sqlite3
import os
import argparse
import sys
from datetime import datetime

# ···················
# : ┬┌─┬  ┌─┐┬ ┬┬─┐ :
# : ├┴┐│  ├┤ │ │├┬┘ :
# : ┴ ┴┴─┘└─┘└─┘┴└─ :
# ···················

class Kleur:
    GROEN = '\033[92m'
    ROOD = '\033[91m'
    GEEL = '\033[93m'
    BLAUW = '\033[94m'
    PAARS = '\033[95m'
    CYAAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

# ····················
# : ┌─┐┌─┐┌┐┌┌─┐┬┌─┐ :
# : │  │ ││││├┤ ││ ┬ :
# : └─┘└─┘┘└┘└  ┴└─┘ :
# ····················

INFO_URL = "https://api.delijn.be/gbfs/station_information.json"
STATUS_URL = "https://api.delijn.be/gbfs/station_status.json"

CSV_BESTAND = "blue_bike_data.csv"
DB_BESTAND  = "blue_bike_data.db"

# ··························
# : ┌─┐┬ ┬┌┐┌┌─┐┌┬┐┬┌─┐┌─┐ :
# : ├┤ │ │││││   │ │├┤ └─┐ :
# : └  └─┘┘└┘└─┘ ┴ ┴└─┘└─┘ :
# ··························

def setup_database():
    try:
        connection = sqlite3.connect(DB_BESTAND)
        cursor = connection.cursor()
        # timestamp als TEXT aangezien SQlite geen DATETIME ondersteunt (blijkbaar)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS bike_status (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                station_id INTEGER,
                station_name TEXT,
                station_lat TEXT,
                station_lon TEXT,
                bikes_available INTEGER,
                bikes_in_use INTEGER
            )
        ''')
            
        connection.commit()
        connection.close()
        print(f"{Kleur.BLAUW}[INFO]{Kleur.RESET} Database in orde.")
    except Exception as e:
        print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Database setup mislukt: {e}")

def fetch_bb_data():
    # verwerkte data komt in list
    try:
        start_tijd = time.time()
        
        # info nodig voor id cross reference te maken met status - status heeft geen naam
        info_resp = requests.get(INFO_URL, timeout=10)
        info_resp.raise_for_status()
        info_data = info_resp.json().get('data', {}).get('stations', [])
        
        # capacity kon ook met num_docks_available van STATUS_URL bron - deze waardes zijn hetzelfde
        station_info = {
            station['station_id']: {
                'naam': station['name'], 
                'capaciteit': station.get('capacity', 0),
                'lat': station['lat'],
                'lon': station['lon']
            } 
            for station in info_data
        }

        # status bevat data over beschikbaarheid
        status_resp = requests.get(STATUS_URL, timeout=10)
        status_resp.raise_for_status()
        status_data = status_resp.json().get('data', {}).get('stations', [])
        
        verwerkte_data = []

        for station in status_data:
            s_id = station.get('station_id')
            info = station_info.get(s_id, {'naam': f"Onbekend (ID: {s_id})", 'capaciteit': 0, 'lat':0, 'lon':0})
            
            naam = info['naam']
            lat = info['lat']
            lon = info['lon']
            capaciteit = info['capaciteit']
            aantal = station.get('num_bikes_available', 0)
            
            # fietsen in gebruik afleiden van maximum capaciteit
            in_gebruik = max(0, capaciteit - aantal)
            
            verwerkte_data.append({
                'tijd': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                'id': s_id,
                'naam': naam,
                'lon': lon,
                'lat': lat,
                'aantal': aantal,
                'in_gebruik': in_gebruik
            })
            
        eind_tijd = time.time()
        print(f"{Kleur.PAARS}[SNELHEID]{Kleur.RESET} {len(verwerkte_data)} stations opgehaald in {round(eind_tijd - start_tijd, 2)} seconden.")
        
        return verwerkte_data

    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 401:
             print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Toegang geweigerd (401): {e}")
        else:
             print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} HTTP fout: {e}")
        return []
    except Exception as e:
        print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} data ophalen mislukt: {e}")
        return []

def toon_diff(oude_list, nieuwe_list):
    # vergelijkt vorige data met nieuwe data en toont verschil (indien aanwezig) - enkel in verbose modus

    # dict voor snelle id lookup
    oude_dict = {item['id']: item for item in oude_list}
    nieuwe_dict = {item['id']: item for item in nieuwe_list}
    
    nieuwe_stations = []
    fietsen_erbij = []
    fietsen_eraf = []

    # wijzigingen zoeken indien er een vorige meting was
    if oude_dict:
        for id, nieuwe_data in nieuwe_dict.items():
            naam = nieuwe_data['naam']
            nieuw_aantal = nieuwe_data['aantal']
            
            if id in oude_dict:
                oud_aantal = oude_dict[id]['aantal']
                
                if oud_aantal != nieuw_aantal:
                    verschil = nieuw_aantal - oud_aantal
                    if verschil > 0:
                        fietsen_erbij.append((naam, f"{Kleur.GROEN}+ {naam}: {oud_aantal} -> {nieuw_aantal} (Beschikbaar: +{verschil}){Kleur.RESET}"))
                    else:
                        fietsen_eraf.append((naam, f"{Kleur.ROOD}- {naam}: {oud_aantal} -> {nieuw_aantal} (Beschikbaar: {verschil}){Kleur.RESET}"))
            else:
                nieuwe_stations.append((naam, f"{Kleur.CYAAN}? Nieuw station: {naam} ({nieuw_aantal} fietsen){Kleur.RESET}"))
    
    # alfabetisch sorteren per categorie
    nieuwe_stations.sort(key=lambda x: x[0].lower())
    fietsen_erbij.sort(key=lambda x: x[0].lower())
    fietsen_eraf.sort(key=lambda x: x[0].lower())
    
    gecombineerde_wijzigingen = [item[1] for item in nieuwe_stations] + \
                                [item[1] for item in fietsen_erbij] + \
                                [item[1] for item in fietsen_eraf]

    print(f"{Kleur.BOLD}---------------------- WIJZIGINGEN ----------------------{Kleur.RESET}")
    if gecombineerde_wijzigingen:
        for wijziging in gecombineerde_wijzigingen:
            print(wijziging)
    else:
        if oude_dict:
            print(f"{Kleur.CYAAN}Geen wijzigingen.{Kleur.RESET}")
        else:
            print(f"{Kleur.CYAAN}Eerste meting: geen wijzigingen.{Kleur.RESET}")
            
    # totalen
    totaal_beschikbaar = sum(item['aantal'] for item in nieuwe_list)
    totaal_in_gebruik = sum(item['in_gebruik'] for item in nieuwe_list)
    totale_capaciteit = totaal_beschikbaar + totaal_in_gebruik

    print(f"{Kleur.BOLD}----------------------- TOTALEN -------------------------{Kleur.RESET}")
    print(f" {Kleur.GROEN}Beschikbaar:             {Kleur.RESET} {totaal_beschikbaar}")
    print(f" {Kleur.ROOD}Fietsen in gebruik:      {Kleur.RESET} {totaal_in_gebruik}")
    print(f" {Kleur.BLAUW}Totale capaciteit:       {Kleur.RESET} {totale_capaciteit}")
    print(f"{Kleur.BOLD}---------------------------------------------------------{Kleur.RESET}")

def schrijf_naar_csv(data_lijst):
    bestand_bestaat = os.path.isfile(CSV_BESTAND)
    try:
        with open(CSV_BESTAND, mode='a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            if not bestand_bestaat:
                writer.writerow(["timestamp", "station_id", "station_name", "lat", "lon", "bikes_available", "bikes_in_use"])
            for item in data_lijst:
                writer.writerow([item['tijd'], item['id'], item['naam'], item['lat'], item['lon'], item['aantal'], item['in_gebruik']])
        
        print(f"{Kleur.GROEN}[SUCCES]{Kleur.RESET} CSV bijgewerkt.")
    except Exception as e:
        print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Schrijven CSV mislukt: {e}")

def schrijf_naar_sqlite(data_lijst):
    # db bestand ook mogelijk indien nodig in toekomst
    try:
        connection = sqlite3.connect(DB_BESTAND)
        cursor = connection.cursor()
        query = 'INSERT INTO bike_status (timestamp, station_id, station_name, station_lat, station_lon, bikes_available, bikes_in_use) VALUES (?, ?, ?, ?, ?, ?, ?)'
        db_data = [(d['tijd'], d['id'], d['naam'], d['lat'], d['lon'], d['aantal'], d['in_gebruik']) for d in data_lijst]
        cursor.executemany(query, db_data)
        connection.commit()
        connection.close()
        print(f"{Kleur.GROEN}[SUCCES]{Kleur.RESET} Database bijgewerkt.")
    except Exception as e:
        print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Schrijven Database mislukt: {e}")

# ··································
# : ┬ ┬┬ ┬┬  ┌─┐┬┌─┬  ┌─┐┌─┐┌─┐┌─┐ :
# : ├─┤│ ││  ├─┘├┴┐│  ├─┤└─┐└─┐├┤  :
# : ┴ ┴└─┘┴─┘┴  ┴ ┴┴─┘┴ ┴└─┘└─┘└─┘ :
# ··································

class SorteerHelpFormatter(argparse.HelpFormatter):
    # sorteert help menu, verder geen nut
    def __init__(self, prog):
        super().__init__(prog, max_help_position=40)

    def add_arguments(self, actions):
        def sorteer_sleutel(action):
            opts = action.option_strings
            if '-h' in opts or '--help' in opts:
                return (3, "")
            groep = 0 if len(opts) > 1 else 1
            naam = max(opts, key=len).lstrip('-')
            return (groep, naam)

        super().add_arguments(sorted(actions, key=sorteer_sleutel))

# ····························································
# : ┌─┐┬  ┬   ┬   ┬ ┬┌─┐┌─┐┌─┐┌┬┐┌─┐┬─┐┌─┐┌─┐┬─┐┌─┐┌┬┐┌┬┐┌─┐ :
# : │  │  │  ┌┼─  ├─┤│ ││ │├┤  ││├─┘├┬┘│ ││ ┬├┬┘├─┤││││││├─┤ :
# : └─┘┴─┘┴  └┘   ┴ ┴└─┘└─┘└  ─┴┘┴  ┴└─└─┘└─┘┴└─┴ ┴┴ ┴┴ ┴┴ ┴ :
# ····························································

if __name__ == "__main__":
    # help menu, nutteloos voor functionaliteit
    parser = argparse.ArgumentParser(
        usage=f"python bluebike.py {Kleur.RESET}[{Kleur.CYAAN}Options{Kleur.RESET}]",
        description=f"{Kleur.BLAUW}Blue-bike Scraper{Kleur.RESET}: Haal station-data op en sla op in CSV en/of DB.",
        formatter_class=SorteerHelpFormatter
    )
    
    parser.add_argument("--csv", action="store_true", help="sla data op in CSV formaat.")
    parser.add_argument("--db", action="store_true", help="sla data op in SQLite database formaat.")
    parser.add_argument("-v", "--verbose", action="store_true", help="toon verschillen met vorige meting.")
    parser.add_argument("-i","--interval", type=int, default=300, help="interval tussen updates, in seconden (default: 300).")

    args = parser.parse_args()

    # opslag formaten bepalen
    if not args.csv and not args.db:
        gebruik_csv = True
        gebruik_db = True
    else:
        gebruik_csv = args.csv
        gebruik_db = args.db

    # banner
    print(f"\n{Kleur.BLAUW}+========================+\n| ╔╗ ╦  ╦ ╦╔═╗╔╗ ╦╦╔═╔═╗ |\n| ╠╩╗║  ║ ║║╣ ╠╩╗║╠╩╗║╣  |\n| ╚═╝╩═╝╚═╝╚═╝╚═╝╩╩ ╩╚═╝ |\n+========================+{Kleur.RESET}\n")
    # algemene info
    print(f"{Kleur.BLAUW}[INFO]{Kleur.RESET} Script gestart met interval van {args.interval} seconden.")
    
    if gebruik_db:
        setup_database()

    # nodig voor toon_diff indien -v, --verbose is opgegeven
    vorige_resultaten = []
    
    # nodig voor time drift te compenseren
    volgende_run = time.time()

    try:
        while True:
            tijdstip = datetime.now().strftime('%H:%M:%S')
            
            # ophalen
            print(f"\n{Kleur.BOLD}========================================================={Kleur.RESET}")
            print(f"{Kleur.GEEL}[{tijdstip}]{Kleur.RESET} Data ophalen via bij Blue-bike...")
            
            huidige_resultaten = fetch_bb_data()
            
            if huidige_resultaten:
                if args.verbose:
                    toon_diff(vorige_resultaten, huidige_resultaten)

                # opslaan
                if gebruik_csv:
                    schrijf_naar_csv(huidige_resultaten)
                if gebruik_db:
                    schrijf_naar_sqlite(huidige_resultaten)
                
                vorige_resultaten = huidige_resultaten
            else:
                print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Geen resultaten ontvangen.")

            volgende_run += args.interval
            slaap_tijd = volgende_run - time.time()
            
            if slaap_tijd > 0:
                print(f"{Kleur.BLAUW}[INFO]{Kleur.RESET} Wachten voor {round(slaap_tijd, 2)} seconden...")
                print(f"{Kleur.BOLD}========================================================={Kleur.RESET}")
                sys.stdout.flush()
                # wachten
                time.sleep(slaap_tijd)
            else:
                print(f"{Kleur.GEEL}[WAARSCHUWING]{Kleur.RESET} Achterstand gedetecteerd. Direct verdergaan...")
                print(f"{Kleur.BOLD}========================================================={Kleur.RESET}")

                # output forceren, garandeert functionaliteit in elke terminal
                sys.stdout.flush()

                volgende_run = time.time() 
            
    except KeyboardInterrupt:
        print(f"\n{Kleur.GEEL}[INFO]{Kleur.RESET} Script gestopt door gebruiker.")