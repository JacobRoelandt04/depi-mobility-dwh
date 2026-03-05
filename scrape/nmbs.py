import requests
import csv
import sqlite3
import os
import argparse
import sys
import math
import time
from datetime import datetime
from collections import defaultdict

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

IRAIL_STATIONS_URL = "https://api.irail.be/stations/?format=json"   # info treinstations
IRAIL_LIVEBOARD_URL = "https://api.irail.be/liveboard/"             # info aankomsten en uren

# dit zijn paden naar de data file - momenteel root dir
DEFAULT_BB_CSV = "../data/bluebike/bluebike.csv"
DEFAULT_BB_DB  = "../data/bluebike/bluebike.db"

# output komt in data
CSV_BESTAND = "../data/nmbs/nmbs.csv"
DB_BESTAND  = "../data/nmbs/nmbs.db"

# om selectie treinstations te maken 
STRAAL_METER = 500

# ··························
# : ┌─┐┬ ┬┌┐┌┌─┐┌┬┐┬┌─┐┌─┐ :
# : ├┤ │ │││││   │ │├┤ └─┐ :
# : └  └─┘┘└┘└─┘ ┴ ┴└─┘└─┘ :
# ··························

def setup_database():
    try:
        connection = sqlite3.connect(DB_BESTAND)
        cursor = connection.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS train_arrivals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                datum TEXT,
                tijd TEXT,
                station_naam TEXT,
                aantal INTEGER
            )
        ''')
        connection.commit()
        connection.close()
        print(f"{Kleur.BLAUW}[INFO]{Kleur.RESET} Database in orde.")
    except Exception as e:
        print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Database setup mislukt: {e}")

def bereken_afstand(lat1, lon1, lat2, lon2):
    # Nodig voor selectie stations
    # Haversine-formule - aftand twee punten bolvormig oppervlak

    # straal aarde
    R = 6371000 
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = math.sin(delta_phi/2.0)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda/2.0)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def lees_bb_data(csv_pad, db_pad, strict_csv, strict_db):
    # lon en lat nodig voor geldige treinstations te bepalen
    bb_stations = {}

    def lees_csv(pad):
        with open(pad, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                s_id = str(row['station_id'])
                if s_id not in bb_stations:
                    bb_stations[s_id] = {'lat': float(row['lat']), 'lon': float(row['lon'])}
        print(f"{Kleur.BLAUW}[INFO]{Kleur.RESET} Blue-bike locaties uitgelezen via CSV ({pad}).")

    def lees_db(pad):
        connection = sqlite3.connect(pad)
        cursor = connection.cursor()
        cursor.execute('SELECT DISTINCT station_id, station_lat, station_lon FROM bike_status')
        for row in cursor.fetchall():
            s_id = str(row[0])
            if s_id not in bb_stations:
                bb_stations[s_id] = {'lat': float(row[1]), 'lon': float(row[2])}
        connection.close()
        print(f"{Kleur.BLAUW}[INFO]{Kleur.RESET} Blue-bike locaties uitgelezen via SQlite Database ({pad}).")

    # Exlusief CSV (indien flag)
    if strict_csv and not strict_db:
        if not os.path.exists(csv_pad):
            print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Opgegeven CSV bestand ({csv_pad}) niet gevonden. Script stopt.")
            sys.exit(1)
        try:
            lees_csv(csv_pad)
        except Exception as e:
            print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Fout bij lezen van CSV: {e}")
            sys.exit(1)
        return list(bb_stations.values())

    # Exlusief db (indien flag)
    if strict_db and not strict_csv:
        if not os.path.exists(db_pad):
            print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Opgegeven DB bestand ({db_pad}) niet gevonden. Script stopt.")
            sys.exit(1)
        try:
            lees_db(db_pad)
        except Exception as e:
            print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Fout bij lezen van SQlite Database: {e}")
            sys.exit(1)
        return list(bb_stations.values())

    # fallback op db als csv faalt - indien beide flags of geen
    if os.path.exists(csv_pad):
        try:
            lees_csv(csv_pad)
            return list(bb_stations.values())
        except Exception as e:
            print(f"{Kleur.GEEL}[WAARSCHUWING]{Kleur.RESET} Fout bij lezen CSV ({e}). Terugvallen op DB...")
    else:
        print(f"{Kleur.GEEL}[WAARSCHUWING]{Kleur.RESET} CSV bestand ({csv_pad}) niet gevonden. Terugvallen op DB...")

    if os.path.exists(db_pad):
        try:
            lees_db(db_pad)
            return list(bb_stations.values())
        except Exception as e:
            print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Fout bij lezen Database fallback: {e}")
            sys.exit(1)
    else:
        print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Zowel input CSV als DB onvindbaar. Script stopt.")
        sys.exit(1)

def fetch_irail_stations():
    # voorlopig alle data nog bijhouden
    try:
        resp = requests.get(IRAIL_STATIONS_URL, timeout=10)
        resp.raise_for_status()
        return resp.json().get('station', [])
    except Exception as e:
        print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Kon NMBS stations niet ophalen: {e}")
        return []

def zoek_stations_binnen_straal(irail_stations, bb_stations, radius):
    gefilterde_stations = []
    # alle NMBS stations vergelijken met alle bb stations - redelijk ongeoptimaliseerd waarschijnlijk
    for i_station in irail_stations:
        i_lat = float(i_station['locationY'])
        i_lon = float(i_station['locationX'])
        
        for bb_station in bb_stations:
            if bereken_afstand(i_lat, i_lon, bb_station['lat'], bb_station['lon']) <= radius:
                gefilterde_stations.append({
                    'id': i_station['id'],
                    'naam': i_station['name']
                })
                break
    return gefilterde_stations

def fetch_aankomsten(station_id, start_timestamp, eind_timestamp, verwerkte_treinen):
    # API werkt met parameters
    params = {'id': station_id, 'arrdep': 'arrival', 'format': 'json'}
    geldige_aankomsten = []
    try:
        resp = requests.get(IRAIL_LIVEBOARD_URL, params=params, timeout=10)
        resp.raise_for_status()
        arrivals = resp.json().get('arrivals', {}).get('arrival', [])
        
        for arr in arrivals:
            voertuig = arr.get('vehicle', 'onbekend')
            geplande_tijd = int(arr.get('time', 0))
            vertraging = int(arr.get('delay', 0))
            # ik ga er van uit dat vertraging nog niet is ingecalculeerd - zoniet wordt dit dubbel aangerekend...
            echte_tijd = geplande_tijd + vertraging
            
            # treinen wegfilteren die grote vertraging hebben of vertraging hebben ingehaald en al vertrokken zijn
            if start_timestamp <= echte_tijd <= eind_timestamp:
                trein_uniek_id = f"{station_id}_{voertuig}_{geplande_tijd}"
                # vermeiden dat zelfde trein twee keer wordt opgeslagen - oorzaak door overlappende time-window 
                if trein_uniek_id not in verwerkte_treinen:
                    verwerkte_treinen.add(trein_uniek_id)
                    geldige_aankomsten.append(echte_tijd)
        return geldige_aankomsten
    except Exception:
        return []

def schrijf_naar_csv(data_lijst):
    bestand_bestaat = os.path.isfile(CSV_BESTAND)
    try:
        with open(CSV_BESTAND, mode='a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            if not bestand_bestaat:
                writer.writerow(["datum", "tijd", "station_naam", "aantal"])
            for item in data_lijst:
                writer.writerow([item['datum'], item['tijd'], item['station_naam'], item['aantal']])
        print(f"{Kleur.GROEN}[SUCCES]{Kleur.RESET} CSV bijgewerkt.")
    except Exception as e:
        print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Schrijven CSV mislukt: {e}")

def schrijf_naar_sqlite(data_lijst):
    try:
        connection = sqlite3.connect(DB_BESTAND)
        cursor = connection.cursor()
        query = 'INSERT INTO train_arrivals (datum, tijd, station_naam, aantal) VALUES (?, ?, ?, ?)'
        db_data = [(d['datum'], d['tijd'], d['station_naam'], d['aantal']) for d in data_lijst]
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
        usage=f"python trein_aankomsten.py {Kleur.RESET}[{Kleur.CYAAN}Options{Kleur.RESET}]",
        description=f"{Kleur.BLAUW}Train Arrival Scraper{Kleur.RESET}: Haalt trein aankomsten op met ingestelde cycli.",
        formatter_class=SorteerHelpFormatter
    )
    
    #flags
    parser.add_argument("--csv", action="store_true", help="sla data op in CSV formaat.")
    parser.add_argument("--db", action="store_true", help="sla data op in SQLite Database formaat.")
    parser.add_argument("-bc", "--bluebike-csv", type=str, default=None, help="pad naar de input bluebike CSV.")
    parser.add_argument("-bd", "--bluebike-db", type=str, default=None, help="pad naar de input bluebike DB.")
    parser.add_argument("-i", "--interval", type=int, default=1800, help="interval tussen updates, in seconden (default: 1800).")
    parser.add_argument("-w", "--window", type=int, default=3600, help="zoekvenster in de toekomst, in sec (default: 3600).")
    parser.add_argument("-sd", "--start-date", type=str, help="startdatum 1e cyclus (YYYYMMDD).")
    parser.add_argument("-st", "--start-time", type=str, help="starttijd 1e cyclus (HH:MM).")

    args = parser.parse_args()

    # opslag formaten bepalen
    gebruik_csv = args.csv
    gebruik_db = args.db
    if not args.csv and not args.db:
        gebruik_csv = gebruik_db = True

    # banner
    print(f"\n{Kleur.BLAUW}+==============+\n| ╔╗╔╔╦╗╔╗ ╔═╗ |\n| ║║║║║║╠╩╗╚═╗ |\n| ╝╚╝╩ ╩╚═╝╚═╝ |\n+==============+{Kleur.RESET}\n")

    if gebruik_db: 
        setup_database()

    print(f"{Kleur.BLAUW}[INFO]{Kleur.RESET} Treinstations filteren...")
    
    # inputtype bepalen
    strict_csv = args.bluebike_csv is not None
    strict_db = args.bluebike_db is not None
    
    csv_pad = args.bluebike_csv if strict_csv else DEFAULT_BB_CSV
    db_pad = args.bluebike_db if strict_db else DEFAULT_BB_DB
    
    # bb data ophalen
    bb_stations = lees_bb_data(csv_pad, db_pad, strict_csv, strict_db)
    # nmbs stations ophalen
    irail_stations = fetch_irail_stations()
    # nmbs stations filteren
    gefilterde_stations = zoek_stations_binnen_straal(irail_stations, bb_stations, STRAAL_METER)
    print(f"{Kleur.PAARS}[RESULTAAT]{Kleur.RESET} {len(gefilterde_stations)} treinstations gevonden met een\n            Blue-bike station op minder dan {STRAAL_METER}m.")

    # indien opgegeven starttijd - handig voor cyclus overeen te stemmen met vaste trein-schemas
    if args.start_date or args.start_time:
        datum_str = args.start_date if args.start_date else datetime.now().strftime("%Y%m%d")
        tijd_str = args.start_time if args.start_time else datetime.now().strftime("%H:%M")
        
        try:
            doel_tijd = datetime.strptime(f"{datum_str} {tijd_str}", "%Y%m%d %H:%M")
            wachttijd = (doel_tijd - datetime.now()).total_seconds()
            
            if wachttijd > 0:
                print(f"{Kleur.BLAUW}[INFO]{Kleur.RESET} Wachten tot opgegeven starttijd: {doel_tijd.strftime('%Y-%m-%d %H:%M:%S')}")
                print(f"Dit duurt nog {int(wachttijd)} seconden...")
                time.sleep(wachttijd)
            else:
                print(f"{Kleur.GEEL}[WAARSCHUWING]{Kleur.RESET} Opgegeven starttijd ({doel_tijd.strftime('%Y-%m-%d %H:%M')}) ligt in het verleden. Script start.")
        except ValueError:
            print(f"{Kleur.ROOD}[FOUT]{Kleur.RESET} Ongeldig formaat voor --start-date of --start-time. Gebruik respectievelijk YYYYMMDD en HH:MM.")
            sys.exit(1)

    verwerkte_treinen = set()
    # time drift tegengaan
    volgende_run = time.time()

    try:
        while True:
            nu = time.time()
            tijdstip_start_str = datetime.fromtimestamp(nu).strftime('%H:%M:%S')
            eind = nu + args.window
            tijdstip_eind_str = datetime.fromtimestamp(eind).strftime('%H:%M:%S')
            
            print(f"\n{Kleur.BOLD}========================================================={Kleur.RESET}")
            print(f"{Kleur.GEEL}[{tijdstip_start_str}]{Kleur.RESET} Aankomsten zoeken tussen {tijdstip_start_str} en {tijdstip_eind_str}...")
            
            nieuwe_groepering = defaultdict(int)
            aantal_nieuwe_treinen = 0
            
            for i, station in enumerate(gefilterde_stations, 1):
                tijden = fetch_aankomsten(station['id'], nu, eind, verwerkte_treinen)
                for timestamp in tijden:
                    dt = datetime.fromtimestamp(timestamp)
                    sleutel = (dt.strftime("%Y%m%d"), dt.strftime("%H:%M:%S"), station['naam'])
                    nieuwe_groepering[sleutel] += 1
                    aantal_nieuwe_treinen += 1
                
                # zelfde lijn in cli behouden
                sys.stdout.write(f"\r{Kleur.CYAAN}[{i}/{len(gefilterde_stations)}]{Kleur.RESET} Voortgang... ")
                sys.stdout.flush()
                
            print(f"\n{Kleur.BLAUW}[INFO]{Kleur.RESET} Data ophalen afgerond. {aantal_nieuwe_treinen} nieuwe aankomsten.")

            verwerkte_data = [{'datum': d, 'tijd': t, 'station_naam': st, 'aantal': a} 
                              for (d, t, st), a in nieuwe_groepering.items()]

            if verwerkte_data:
                if gebruik_csv: schrijf_naar_csv(verwerkte_data)
                if gebruik_db:  schrijf_naar_sqlite(verwerkte_data)
            else:
                print(f"{Kleur.CYAAN}[INFO]{Kleur.RESET} Geen nieuwe treinen binnen tijdsvenster.")

            volgende_run += args.interval
            slaap_tijd = volgende_run - time.time()
            
            if slaap_tijd > 0:
                print(f"{Kleur.BLAUW}[INFO]{Kleur.RESET} Wachten voor {round(slaap_tijd, 2)} seconden...")
                time.sleep(slaap_tijd)
            else:
                print(f"{Kleur.GEEL}[WAARSCHUWING]{Kleur.RESET} Achterstand gedetecteerd. Verdergaan...")
                volgende_run = time.time()

    except KeyboardInterrupt:
        print(f"\n{Kleur.GEEL}[INFO]{Kleur.RESET} Script gestopt door gebruiker.")