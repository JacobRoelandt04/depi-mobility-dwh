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

URL = "https://blue-bike.be/wp-json/v1/location"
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
                bikes_available INTEGER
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
        response = requests.get(URL, timeout=15)
        response.raise_for_status()
        data = response.json()
        
        verwerkte_data = []
        
        for locatie in data:
            entry = {
                'tijd': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                'id': locatie.get('id'),
                'naam': locatie.get('name', 'Onbekend'), #'Onbekend' als fallback
                'aantal': locatie.get('bikes_available', 0)
            }
            verwerkte_data.append(entry)
        print(f"{Kleur.BLAUW}[INFO]{Kleur.RESET} {len(verwerkte_data)} locaties gevonden")
        return verwerkte_data

    except Exception as e:
        print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Ophalen data mislukt: {e}")
        return []

def toon_diff(oude_list, nieuwe_list):
    # vergelijkt vorige data met nieuwe data en toont verschil (indien aanwezig)
    # ongetest want data verandert nooit???

    # dict voor snelle id lookup
    oude_dict = {item['id']: item for item in oude_list}
    nieuwe_dict = {item['id']: item for item in nieuwe_list}
    
    wijzigingen = []

    for id, nieuwe_data in nieuwe_dict.items():
        naam = nieuwe_data['naam']
        nieuw_aantal = nieuwe_data['aantal']
        
        if id in oude_dict:
            oud_aantal = oude_dict[id]['aantal']
            
            if oud_aantal != nieuw_aantal:
                verschil = nieuw_aantal - oud_aantal
                if verschil > 0:
                    wijzigingen.append(f"{Kleur.GROEN}+ {naam}: {oud_aantal} -> {nieuw_aantal} (Beschikbaar: +{verschil}){Kleur.RESET}")
                else:
                    wijzigingen.append(f"{Kleur.ROOD}- {naam}: {oud_aantal} -> {nieuw_aantal} (Beschikbaar: {verschil}){Kleur.RESET}")
        else:
            wijzigingen.append(f"{Kleur.CYAAN}? Nieuw station: {naam} ({nieuw_aantal} fietsen){Kleur.RESET}")
    
    if wijzigingen:
        print(f"{Kleur.BOLD}---------------------- WIJZIGINGEN ----------------------{Kleur.RESET}")
        for wijziging in wijzigingen:
            print(wijziging)
        print(f"{Kleur.BOLD}---------------------------------------------------------{Kleur.RESET}")
    else:
        print(f"{Kleur.BOLD}---------------------------------------------------------{Kleur.RESET}")
        print(f"{Kleur.CYAAN}Geen wijzigingen.{Kleur.RESET}")
        print(f"{Kleur.BOLD}---------------------------------------------------------{Kleur.RESET}")

def schrijf_naar_csv(data_lijst):
    bestand_bestaat = os.path.isfile(CSV_BESTAND)
    try:
        with open(CSV_BESTAND, mode='a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            if not bestand_bestaat:
                writer.writerow(["timestamp", "station_id", "station_name", "bikes_available"])
            for item in data_lijst:
                writer.writerow([item['tijd'], item['id'], item['naam'], item['aantal']])
        
        print(f"{Kleur.GROEN}[SUCCES]{Kleur.RESET} CSV bijgewerkt.")
    except Exception as e:
        print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Schrijven CSV mislukt: {e}")

def schrijf_naar_sqlite(data_lijst):
    try:
        connection = sqlite3.connect(DB_BESTAND)
        cursor = connection.cursor()
        query = 'INSERT INTO bike_status (timestamp, station_id, station_name, bikes_available) VALUES (?, ?, ?, ?)'
        db_data = [(d['tijd'], d['id'], d['naam'], d['aantal']) for d in data_lijst]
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

    try:
        while True:
            tijdstip = datetime.now().strftime('%H:%M:%S')
            
            # ophalen
            print(f"\n{Kleur.BOLD}========================================================={Kleur.RESET}")
            print(f"{Kleur.GEEL}[{tijdstip}]{Kleur.RESET} Data ophalen bij Blue-bike...")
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

            print(f"{Kleur.BLAUW}[INFO]{Kleur.RESET} Wachten voor {args.interval} seconden...")
            print(f"{Kleur.BOLD}========================================================={Kleur.RESET}")
            
            # output forceren, garandeert functionaliteit in elke terminal
            sys.stdout.flush()
            
            # wachten
            time.sleep(args.interval)
            
    except KeyboardInterrupt:
        print(f"\n{Kleur.GEEL}[INFO]{Kleur.RESET} Script gestopt door gebruiker.")