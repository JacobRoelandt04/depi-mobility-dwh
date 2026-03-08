import requests
import csv
import sqlite3
import os
import argparse
import sys
import math
import time
import re
from datetime import datetime
from collections import defaultdict
import mysql.connector
from dotenv import load_dotenv
from geopy.geocoders import Nominatim

huidige_map = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(huidige_map)
etl_map = os.path.join(project_root, 'dwh', 'etl-mariadb')
sys.path.insert(0, etl_map)

from location_helper import get_location_keys

class Color:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    PURPLE = '\033[95m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

IRAIL_STATIONS_URL = "https://api.irail.be/stations/?format=json"
IRAIL_LIVEBOARD_URL = "https://api.irail.be/liveboard/"

DEFAULT_BB_CSV = "../data/bluebike/bluebike.csv"
DEFAULT_BB_DB  = "../data/bluebike/bluebike.db"
CSV_FILE = "../data/nmbs/nmbs.csv"
DB_FILE  = "../data/nmbs/nmbs.db"

RADIUS_M = 500

def log_message(message, level="INFO"):
    colors = {"INFO": Color.BLUE, "FOUT": Color.RED, "WAARSCHUWING": Color.YELLOW, "SUCCES": Color.GREEN, "RESULTAAT": Color.PURPLE}
    print(f"{colors.get(level, Color.RESET)}[{level}]{Color.RESET} {message}")

def setup_database():
    try:
        with sqlite3.connect(DB_FILE) as connection:
            connection.execute('''
                CREATE TABLE IF NOT EXISTS train_arrivals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT,
                    time TEXT,
                    station_name TEXT,
                    count INTEGER
                )
            ''')
        log_message("Database in orde.", "INFO")
    except Exception as e:
        log_message(f"Database setup mislukt: {e}", "FOUT")

def calculate_distance(lat1, lon1, lat2, lon2):
    radius_earth = 6371000 
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi/2.0)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda/2.0)**2
    return radius_earth * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))

def parse_csv_locations(path, locations_dict):
    with open(path, mode='r', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            # Let op: we slaan nu ook de 'id' op om KeyError te voorkomen
            locations_dict[str(row['station_id'])] = {'id': str(row['station_id']), 'lat': float(row['lat']), 'lon': float(row['lon'])}
    log_message(f"Blue-bike locaties uitgelezen via CSV ({path}).", "INFO")

def parse_db_locations(path, locations_dict):
    with sqlite3.connect(path) as connection:
        for row in connection.execute('SELECT DISTINCT station_id, station_lat, station_lon FROM bike_status').fetchall():
            # Let op: we slaan nu ook de 'id' op om KeyError te voorkomen
            locations_dict[str(row[0])] = {'id': str(row[0]), 'lat': float(row[1]), 'lon': float(row[2])}
    log_message(f"Blue-bike locaties uitgelezen via SQlite Database ({path}).", "INFO")

def read_bike_data(csv_path, db_path, strict_csv, strict_db):
    bike_stations = {}

    if strict_csv and not strict_db:
        if not os.path.exists(csv_path):
            log_message(f"Opgegeven CSV bestand ({csv_path}) niet gevonden. Script stopt.", "FOUT")
            sys.exit(1)
        parse_csv_locations(csv_path, bike_stations)
        return list(bike_stations.values())

    if strict_db and not strict_csv:
        if not os.path.exists(db_path):
            log_message(f"Opgegeven DB bestand ({db_path}) niet gevonden. Script stopt.", "FOUT")
            sys.exit(1)
        parse_db_locations(db_path, bike_stations)
        return list(bike_stations.values())

    if os.path.exists(csv_path):
        try:
            parse_csv_locations(csv_path, bike_stations)
            return list(bike_stations.values())
        except Exception as e:
            log_message(f"Fout bij lezen CSV ({e}). Terugvallen op DB...", "WAARSCHUWING")
    else:
        log_message(f"CSV bestand ({csv_path}) niet gevonden. Terugvallen op DB...", "WAARSCHUWING")

    if os.path.exists(db_path):
        try:
            parse_db_locations(db_path, bike_stations)
            return list(bike_stations.values())
        except Exception as e:
            log_message(f"Fout bij lezen Database fallback: {e}", "FOUT")
            sys.exit(1)
    else:
        log_message("Zowel input CSV als DB onvindbaar. Script stopt.", "FOUT")
        sys.exit(1)

def fetch_train_stations():
    try:
        response = requests.get(IRAIL_STATIONS_URL, timeout=10)
        response.raise_for_status()
        return response.json().get('station', [])
    except Exception as e:
        log_message(f"Kon NMBS stations niet ophalen: {e}", "FOUT")
        return []

def filter_stations_by_radius(train_stations, bike_stations, radius):
    filtered = []
    for ts in train_stations:
        # Zoek ALLE blue-bike stations binnen de radius
        nearby_bikes = [
            bs['id'] for bs in bike_stations 
            if calculate_distance(float(ts['locationY']), float(ts['locationX']), bs['lat'], bs['lon']) <= radius
        ]
        
        if nearby_bikes:
            filtered.append({
                'id': ts['id'], 
                'name': ts['name'],
                'lat': float(ts['locationY']),
                'lon': float(ts['locationX']),
                'bluebike_ids': nearby_bikes # Bewaar de lijst van gekoppelde stations
            })
    return filtered

def fetch_arrivals(station_id, start_timestamp, end_timestamp, processed_trains):
    valid_arrivals = []
    try:
        response = requests.get(IRAIL_LIVEBOARD_URL, params={'id': station_id, 'arrdep': 'arrival', 'format': 'json'}, timeout=10)
        response.raise_for_status()
        
        for arr in response.json().get('arrivals', {}).get('arrival', []):
            vehicle = arr.get('vehicle', 'onbekend')
            planned_time = int(arr.get('time', 0))
            actual_time = planned_time + int(arr.get('delay', 0))
            
            if start_timestamp <= actual_time <= end_timestamp:
                unique_train_id = f"{station_id}_{vehicle}_{planned_time}"
                if unique_train_id not in processed_trains:
                    processed_trains.add(unique_train_id)
                    valid_arrivals.append(actual_time)
        return valid_arrivals
    except Exception:
        return []

def find_nmbs_location_key(station_name, lat, lon, cursor):
    """
    Zoekt de LocationKey voor een NMBS station via een geprioriteerde string-matching logica.
    Prioriteit:
    1. Exacte match op Plaatsnaam (Municipality)
    2. Exacte match op Hoofdgemeente (MainMunicipality)
    3. Match op geparseerde delen van Plaatsnaam (splitsing op '-')
    4. Match op geparseerde delen van Hoofdgemeente (splitsing op '-')
    Fallback naar geocoding bij 0 of >1 matches.
    """
    cursor.execute("SELECT LocationKey, Zipcode, Municipality, MainMunicipality FROM DimLocation")
    dim_cache = cursor.fetchall()
    
    stat_clean = station_name.strip().lower()
    stat_parts = set([p.strip() for p in re.split(r'[-/ ]', stat_clean) if p.strip()])

    def trigger_fallback(reason):
        log_message(f"Fallback getriggerd voor station: {station_name} ({reason})", "WAARSCHUWING")
        try:
            time.sleep(3) 
            geolocator = Nominatim(user_agent="depi_nmbs_scraper_g07")
            location = geolocator.reverse(f"{lat}, {lon}", exactly_one=True, timeout=10)
            
            if location and 'address' in location.raw:
                postcode = location.raw['address'].get('postcode')
                if postcode:
                    loc_map = get_location_keys([postcode], cursor)
                    return loc_map.get(postcode)
        except Exception as e:
            log_message(f"Geopy fallback mislukt voor {station_name}: {e}", "FOUT")
        return None

    matches = set([row[0] for row in dim_cache if row[2] and stat_clean == str(row[2]).lower()])
    if len(matches) == 1: return list(matches)[0]
    if len(matches) > 1: return trigger_fallback(f"Niveau 1: Meerdere matches ({len(matches)})")

    matches = set([row[0] for row in dim_cache if row[3] and stat_clean == str(row[3]).lower()])
    if len(matches) == 1: return list(matches)[0]
    if len(matches) > 1: return trigger_fallback(f"Niveau 2: Meerdere matches ({len(matches)})")

    matches = set()
    for row in dim_cache:
        if row[2]:
            mun_parts = set([p.strip() for p in re.split(r'[-/ ]', str(row[2]).lower()) if p.strip()])
            if stat_parts.intersection(mun_parts):
                matches.add(row[0])
                
    if len(matches) == 1: return list(matches)[0]
    if len(matches) > 1: return trigger_fallback(f"Niveau 3: Meerdere matches ({len(matches)})")

    matches = set()
    for row in dim_cache:
        if row[3]:
            main_mun_parts = set([p.strip() for p in re.split(r'[-/ ]', str(row[3]).lower()) if p.strip()])
            if stat_parts.intersection(main_mun_parts):
                matches.add(row[0])
                
    if len(matches) == 1: return list(matches)[0]
    if len(matches) > 1: return trigger_fallback(f"Niveau 4: Meerdere matches ({len(matches)})")

    return trigger_fallback("0 matches gevonden in DimLocation")

def write_to_csv(data_list):
    file_exists = os.path.isfile(CSV_FILE)
    try:
        # Bescherming: unieke treinen eruit filteren zodat we geen dubbele rijen maken per bluebike station
        unique_data = {}
        for d in data_list:
            unique_data[(d['date'], d['time'], d['station_name'])] = d['count']

        with open(CSV_FILE, mode='a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(["date", "time", "station_name", "count"])
            writer.writerows([[k[0], k[1], k[2], v] for k, v in unique_data.items()])
        log_message("CSV bijgewerkt.", "SUCCES")
    except Exception as e:
        log_message(f"Schrijven CSV mislukt: {e}", "FOUT")

def write_to_sqlite(data_list):
    try:
        # Bescherming: unieke treinen eruit filteren
        unique_data = {}
        for d in data_list:
            unique_data[(d['date'], d['time'], d['station_name'])] = d['count']

        with sqlite3.connect(DB_FILE) as connection:
            connection.executemany(
                'INSERT INTO train_arrivals (date, time, station_name, count) VALUES (?, ?, ?, ?)',
                [(k[0], k[1], k[2], v) for k, v in unique_data.items()]
            )
        log_message("SQLite Database bijgewerkt.", "SUCCES")
    except Exception as e:
        log_message(f"Schrijven Database mislukt: {e}", "FOUT")

def write_stations_to_dwh(stations):
    load_dotenv()
    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASS"),
            database=os.getenv("DB_NAME")
        )
        cursor = connection.cursor()
        
        cursor.execute("SELECT NMBSStationKey FROM DimNMBSStation")
        bestaande_stations = set(int(row[0]) for row in cursor.fetchall())

        query_station = """
            INSERT INTO DimNMBSStation (NMBSStationKey, StationName, LocationKey) 
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE StationName=VALUES(StationName), LocationKey=VALUES(LocationKey)
        """
        
        nieuwe_stations_toegevoegd = 0
        for st in stations:
            clean_station_id = int(str(st['id']).replace('BE.NMBS.', ''))
            
            if clean_station_id not in bestaande_stations:
                loc_key = find_nmbs_location_key(st['name'], st['lat'], st['lon'], cursor)
                cursor.execute(query_station, (clean_station_id, st['name'], loc_key))
                nieuwe_stations_toegevoegd += 1
            
        connection.commit()
        cursor.close()
        connection.close()
        
        if nieuwe_stations_toegevoegd > 0:
            log_message(f"DWH: {nieuwe_stations_toegevoegd} nieuwe NMBS stations bijgewerkt inclusief locaties.", "SUCCES")
        else:
            log_message("DWH: Alle NMBS stations waren al gekend. Opstart gecached.", "INFO")
    except Exception as e:
        log_message(f"DWH station update mislukt: {e}", "FOUT")

def write_to_dwh(data_list):
    load_dotenv()
    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASS"),
            database=os.getenv("DB_NAME")
        )
        cursor = connection.cursor()
        
        query_fact = """
            INSERT IGNORE INTO FactNMBSArrivals (NMBSStationKey, DateKey, TimeKey, BlueBikeStationKey, ArrivalCount)
            VALUES (%s, %s, %s, %s, %s)
        """
        
        current_date_str = datetime.now().strftime("%Y%m%d")
        
        for d in data_list:
            if d['count'] < 0 or d['date'] > current_date_str:
                continue
            
            time_key_int = int(str(d['time']).replace(':', ''))
            date_key_int = int(d['date'])
            clean_station_id = int(str(d['station_id']).replace('BE.NMBS.', ''))
                
            # Schrijf weg INCLUSIEF de BlueBikeStationKey
            cursor.execute(query_fact, (clean_station_id, date_key_int, time_key_int, int(d['bluebike_id']), d['count']))

        connection.commit()
        cursor.close()
        connection.close()
        log_message("DWH: Aankomsten bijgewerkt (inclusief BlueBikeStationKey).", "SUCCES")
    except Exception as e:
        log_message(f"DWH aankomsten update mislukt: {e}", "FOUT")

if __name__ == "__main__":
    # 1. Leg de tijd onmiddellijk vast bij het opstarten van het script
    script_start_tijd = time.time()

    parser = argparse.ArgumentParser(
        usage=f"python nmbs.py {Color.RESET}[{Color.CYAN}Options{Color.RESET}]",
        description=f"{Color.BLUE}Train Arrival Scraper{Color.RESET}: Haalt trein aankomsten op met ingestelde cycli.",
    )
    
    parser.add_argument("--csv", action="store_true", help="sla data op in CSV formaat.")
    parser.add_argument("--db", action="store_true", help="sla data op in SQLite Database formaat.")
    parser.add_argument("--dwh", action="store_true", help="sla data op in het Data Warehouse (MariaDB).")
    parser.add_argument("-q", "--quiet", action="store_true", help="onderdruk alle terminal output.")
    parser.add_argument("-bc", "--bluebike-csv", type=str, default=None, help="pad naar de input bluebike CSV.")
    parser.add_argument("-bd", "--bluebike-db", type=str, default=None, help="pad naar de input bluebike DB.")
    parser.add_argument("-i", "--interval", type=int, default=1800, help="interval tussen updates, in seconden (default: 1800).")
    parser.add_argument("-w", "--window", type=int, default=3600, help="zoekvenster in de toekomst, in sec (default: 3600).")
    parser.add_argument("-sd", "--start-date", type=str, help="startdatum 1e cyclus (YYYYMMDD).")
    parser.add_argument("-st", "--start-time", type=str, help="starttijd 1e cyclus (HH:MM).")
    parser.add_argument("-s", "--single-run", action="store_true", help="voer het script slechts één keer uit en stop daarna.")

    args = parser.parse_args()

    if args.quiet:
        sys.stdout = open(os.devnull, 'w')

    use_csv = args.csv or not (args.csv or args.db)
    use_db = args.db or not (args.csv or args.db)
    use_dwh = args.dwh

    print(f"\n{Color.BLUE}+==============+\n| ╔╗╔╔╦╗╔╗ ╔═╗ |\n| ║║║║║║╠╩╗╚═╗ |\n| ╝╚╝╩ ╩╚═╝╚═╝ |\n+==============+{Color.RESET}\n")
    if args.single_run:
        print(f"{Color.BLUE}[INFO]{Color.RESET} Single-run.\n")

    if use_db: 
        setup_database()

    log_message("Treinstations filteren...", "INFO")
    
    strict_csv = args.bluebike_csv is not None
    strict_db = args.bluebike_db is not None
    csv_path = args.bluebike_csv if strict_csv else DEFAULT_BB_CSV
    db_path = args.bluebike_db if strict_db else DEFAULT_BB_DB
    
    bike_stations = read_bike_data(csv_path, db_path, strict_csv, strict_db)
    train_stations = fetch_train_stations()
    filtered_stations = filter_stations_by_radius(train_stations, bike_stations, RADIUS_M)
    
    log_message(f"{len(filtered_stations)} treinstations gevonden met een Blue-bike station op minder dan {RADIUS_M}m.", "RESULTAAT")

    if use_dwh and filtered_stations:
        write_stations_to_dwh(filtered_stations)

    # Behandel handmatige starttijden via argumenten
    if args.start_date or args.start_time:
        date_str = args.start_date or datetime.now().strftime("%Y%m%d")
        time_str = args.start_time or datetime.now().strftime("%H:%M")
        
        try:
            target_time = datetime.strptime(f"{date_str} {time_str}", "%Y%m%d %H:%M")
            wait_time = (target_time - datetime.now()).total_seconds()
            
            if wait_time > 0:
                log_message(f"Wachten tot opgegeven starttijd: {target_time.strftime('%Y-%m-%d %H:%M:%S')}", "INFO")
                print(f"Dit duurt nog {int(wait_time)} seconden...")
                time.sleep(wait_time)
                script_start_tijd = time.time() # Update de starttijd na het wachten
            else:
                log_message(f"Opgegeven starttijd ({target_time.strftime('%Y-%m-%d %H:%M')}) ligt in het verleden. Script start.", "WAARSCHUWING")
                script_start_tijd = target_time.timestamp() # Gebruik de tijd in het verleden als basis
        except ValueError:
            log_message("Ongeldig formaat voor --start-date of --start-time. Gebruik respectievelijk YYYYMMDD en HH:MM.", "FOUT")
            sys.exit(1)

    processed_trains = set()
    
    # 2. Zet de volgende run (en het eerste tijdsvenster) gelijk aan de logische opstarttijd
    next_run = script_start_tijd

    try:
        while True:
            # 1. Logische tijd (het zoekvenster voor de API en database)
            current_time = next_run
            end_time = current_time + args.window
            start_str = datetime.fromtimestamp(current_time).strftime('%H:%M:%S')
            end_str = datetime.fromtimestamp(end_time).strftime('%H:%M:%S')
            
            huidige_kloktijd_str = datetime.now().strftime('%H:%M:%S')
            
            print(f"\n{Color.BOLD}========================================================={Color.RESET}")
            print(f"{Color.YELLOW}[{huidige_kloktijd_str}]{Color.RESET} Aankomsten zoeken tussen {start_str} en {end_str}...")
            
            new_grouping = defaultdict(int)
            new_train_count = 0
            
            for index, station in enumerate(filtered_stations, 1):
                arrival_times = fetch_arrivals(station['id'], current_time, end_time, processed_trains)
                
                for timestamp in arrival_times:
                    dt = datetime.fromtimestamp(timestamp)
                    for bb_id in station['bluebike_ids']:
                        key = (dt.strftime("%Y%m%d"), dt.strftime("%H:%M:%S"), station['id'], station['name'], bb_id)
                        new_grouping[key] += 1
                    new_train_count += 1
                
                sys.stdout.write(f"\r{Color.CYAN}[{index}/{len(filtered_stations)}]{Color.RESET} Voortgang... ")
                sys.stdout.flush()
                
            print()
            log_message(f"Data ophalen afgerond. {new_train_count} nieuwe treinen verwerkt.", "INFO")

            processed_data = [{'date': d, 'time': t, 'station_id': sid, 'station_name': st, 'bluebike_id': bb_id, 'count': c} 
                              for (d, t, sid, st, bb_id), c in new_grouping.items()]

            if processed_data:
                if use_csv: write_to_csv(processed_data)
                if use_db:  write_to_sqlite(processed_data)
                if use_dwh: write_to_dwh(processed_data)
            else:
                log_message("Geen nieuwe treinen binnen tijdsvenster.", "INFO")

            if not args.single_run:
                next_run += args.interval
                
                # Bereken hoelang we moeten wachten ten opzichte van de ECHTE huidige tijd
                sleep_duration = next_run - time.time()
                
                if sleep_duration > 0:
                    log_message(f"Wachten voor {round(sleep_duration, 2)} seconden...", "INFO")
                    time.sleep(sleep_duration)
                else:
                    log_message("Achterstand gedetecteerd. Direct verdergaan met het volgende aaneengesloten zoekvenster...", "WAARSCHUWING")
            else:
                print(f"{Color.BLUE}[INFO]{Color.RESET} Single-run: script beëindigd.")
                break

    except KeyboardInterrupt:
            print(f"\n{Color.YELLOW}[INFO]{Color.RESET} Script gestopt door gebruiker.")