import requests
import csv
import time
import sqlite3
import os
import argparse
import sys
import re
from datetime import datetime

class TerminalColor:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    PURPLE = '\033[95m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

URL_WEBSITE_LOCATIONS = "https://api.blue-bike.be/v4/location/website"
URL_PUBLIC_LOCATIONS = "https://api.blue-bike.be/pub/location"
URL_WP_LOCATIONS = "https://blue-bike.be/wp-json/v1/location"

FILE_CSV = "../data/bluebike/bluebike.csv"
FILE_DB = "../data/bluebike/bluebike.db"

def initialize_database():
    try:
        with sqlite3.connect(FILE_DB) as connection:
            connection.execute('''
                CREATE TABLE IF NOT EXISTS bike_status (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    station_id INTEGER,
                    station_name TEXT,
                    zipcode TEXT,
                    lat REAL,
                    lon REAL,
                    capacity INTEGER,
                    bikes_available INTEGER,
                    bikes_in_use INTEGER,
                    min_rate REAL,
                    min_rate_ebike REAL
                )
            ''')
        print(f"{TerminalColor.BLUE}[INFO]{TerminalColor.RESET} Database in orde.")
    except Exception as error:
        print(f"{TerminalColor.RED}[FOUT]{TerminalColor.RESET} Database setup mislukt: {error}")

def fetch_json_data(url):
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    payload = response.json()
    return payload.get('data', []) if isinstance(payload, dict) else payload

def parse_float(value, default=0.0):
    try:
        return float(value)
    except (ValueError, TypeError):
        return default

def extract_rate(rate_string):
    match = re.search(r'([\d,.]+)', str(rate_string))
    return float(match.group(1).replace(',', '.')) if match else 0.0

def fetch_bluebike_stations():
    try:
        start_time = time.time()
        
        website_data = fetch_json_data(URL_WEBSITE_LOCATIONS)
        public_data = {str(st.get('id', st.get('station_id', ''))): st for st in fetch_json_data(URL_PUBLIC_LOCATIONS)}
        wp_data = {str(st.get('id', st.get('station_id', ''))): st for st in fetch_json_data(URL_WP_LOCATIONS)}

        processed_stations = []
        current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        for station in website_data:
            station_id = str(station.get('id', station.get('station_id', '')))
            if not station_id:
                continue
                
            station_name = station.get('name', f"Onbekend (ID: {station_id})")
            
            zipcode = ""
            address = station.get('address', '')
            if isinstance(address, str):
                match_zipcode = re.search(r'\b[1-9][0-9]{3}\b', address)
                if match_zipcode:
                    zipcode = match_zipcode.group(0)
                        
            latitude = station.get('latitude', station.get('lat', ''))
            longitude = station.get('longitude', station.get('lon', ''))
            
            if (latitude == '' or longitude == '') and isinstance(station.get('geolocation'), dict):
                latitude = station['geolocation'].get('latitude', station['geolocation'].get('lat', 0.0))
                longitude = station['geolocation'].get('longitude', station['geolocation'].get('lon', 0.0))
            
            latitude = parse_float(latitude)
            longitude = parse_float(longitude)
            
            capacity = int(station.get('max_capacity', 0))
            bikes_available = int(station.get('total_bikes_available', 0))
            bikes_in_use = int(public_data.get(station_id, {}).get('bikes_in_use', 0))
            
            wp_station = wp_data.get(station_id, {})
            wp_details_main = wp_station.get('details', {}) if isinstance(wp_station.get('details'), dict) else {}
            wp_lang = wp_details_main.get('nl', {}) if isinstance(wp_details_main.get('nl'), dict) else {}
            wp_details = wp_lang.get('details', {}) if isinstance(wp_lang.get('details'), dict) else {}
            
            min_rate = extract_rate(wp_details.get('min_rate', '')) if isinstance(wp_details, dict) else 0.0
            min_rate_ebike = extract_rate(wp_details.get('min_rate_ebike', '')) if isinstance(wp_details, dict) else 0.0
            
            processed_stations.append({
                'timestamp': current_timestamp,
                'id': station_id,
                'name': station_name,
                'zipcode': str(zipcode).strip(),
                'longitude': longitude,
                'latitude': latitude,
                'capacity': capacity,
                'bikes_available': bikes_available,
                'bikes_in_use': bikes_in_use,
                'min_rate': min_rate,
                'min_rate_ebike': min_rate_ebike
            })
            
        elapsed_time = round(time.time() - start_time, 2)
        print(f"{TerminalColor.PURPLE}[SNELHEID]{TerminalColor.RESET} {len(processed_stations)} stations opgehaald in {elapsed_time} seconden.")
        return processed_stations

    except requests.exceptions.HTTPError as error:
        error_msg = "Toegang geweigerd (401)" if error.response.status_code == 401 else "HTTP fout"
        print(f"{TerminalColor.RED}[FOUT]{TerminalColor.RESET} {error_msg}: {error}")
        return []
    except Exception as error:
        print(f"{TerminalColor.RED}[FOUT]{TerminalColor.RESET} data ophalen mislukt: {error}")
        return []

def print_station_differences(previous_stations, current_stations):
    previous_dict = {st['id']: st for st in previous_stations}
    changes = []
    
    for current in current_stations:
        station_id = current['id']
        name = current['name']
        new_count = current['bikes_available']
        capacity = current['capacity']
        
        if station_id in previous_dict:
            old_count = previous_dict[station_id]['bikes_available']
            diff = new_count - old_count
            if diff > 0:
                changes.append((name, f"{TerminalColor.GREEN}+ {name}: {old_count} -> {new_count} (Beschikbaar: +{diff} / {capacity}){TerminalColor.RESET}"))
            elif diff < 0:
                changes.append((name, f"{TerminalColor.RED}- {name}: {old_count} -> {new_count} (Beschikbaar: {diff} / {capacity}){TerminalColor.RESET}"))
        else:
            changes.append((name, f"{TerminalColor.CYAN}? Nieuw station: {name} ({new_count} fietsen / max {capacity}){TerminalColor.RESET}"))
            
    changes.sort(key=lambda x: x[0].lower())
    
    print(f"{TerminalColor.BOLD}---------------------- WIJZIGINGEN ----------------------{TerminalColor.RESET}")
    if changes:
        for _, change_str in changes:
            print(change_str)
    else:
        print(f"{TerminalColor.CYAN}{'Geen wijzigingen.' if previous_dict else 'Eerste meting: geen wijzigingen.'}{TerminalColor.RESET}")
            
    total_available = sum(st['bikes_available'] for st in current_stations)
    total_in_use = sum(st['bikes_in_use'] for st in current_stations)
    total_capacity = sum(st['capacity'] for st in current_stations)

    print(f"{TerminalColor.BOLD}----------------------- TOTALEN -------------------------{TerminalColor.RESET}")
    print(f" {TerminalColor.GREEN}Beschikbaar:             {TerminalColor.RESET} {total_available}")
    print(f" {TerminalColor.RED}Fietsen in gebruik:      {TerminalColor.RESET} {total_in_use}")
    print(f" {TerminalColor.BLUE}Totale inzetbare fietsen:{TerminalColor.RESET} {total_available + total_in_use}")
    print(f" {TerminalColor.PURPLE}Maximale capaciteit:     {TerminalColor.RESET} {total_capacity}")
    print(f"{TerminalColor.BOLD}---------------------------------------------------------{TerminalColor.RESET}")

def save_stations_to_csv(stations):
    file_exists = os.path.isfile(FILE_CSV)
    try:
        with open(FILE_CSV, mode='a', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            if not file_exists:
                writer.writerow(["timestamp", "station_id", "station_name", "zipcode", "lat", "lon", "capacity", "bikes_available", "bikes_in_use", "min_rate", "min_rate_ebike"])
            
            writer.writerows([[st['timestamp'], st['id'], st['name'], st['zipcode'], st['latitude'], st['longitude'], st['capacity'], st['bikes_available'], st['bikes_in_use'], st['min_rate'], st['min_rate_ebike']] for st in stations])
        print(f"{TerminalColor.GREEN}[SUCCES]{TerminalColor.RESET} CSV bijgewerkt.")
    except Exception as error:
        print(f"{TerminalColor.RED}[FOUT]{TerminalColor.RESET} Schrijven CSV mislukt: {error}")

def save_stations_to_database(stations):
    try:
        with sqlite3.connect(FILE_DB) as connection:
            query = 'INSERT INTO bike_status (timestamp, station_id, station_name, zipcode, lat, lon, capacity, bikes_available, bikes_in_use, min_rate, min_rate_ebike) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)'
            data_tuples = [(st['timestamp'], st['id'], st['name'], st['zipcode'], st['latitude'], st['longitude'], st['capacity'], st['bikes_available'], st['bikes_in_use'], st['min_rate'], st['min_rate_ebike']) for st in stations]
            connection.executemany(query, data_tuples)
        print(f"{TerminalColor.GREEN}[SUCCES]{TerminalColor.RESET} Database bijgewerkt.")
    except Exception as error:
        print(f"{TerminalColor.RED}[FOUT]{TerminalColor.RESET} Schrijven Database mislukt: {error}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        usage=f"python bluebike.py {TerminalColor.RESET}[{TerminalColor.CYAN}Options{TerminalColor.RESET}]",
        description=f"{TerminalColor.BLUE}Blue-bike Scraper{TerminalColor.RESET}: Haal station-data op en sla op in CSV en/of DB.",
    )
    
    parser.add_argument("--csv", action="store_true", help="sla data op in CSV formaat.")
    parser.add_argument("--db", action="store_true", help="sla data op in SQLite Database formaat.")
    parser.add_argument("-v", "--verbose", action="store_true", help="toon verschillen met vorige meting.")
    parser.add_argument("-i", "--interval", type=int, default=300, help="interval tussen updates, in seconden (default: 300).")
    parser.add_argument("-q", "--quiet", action="store_true", help="onderdruk alle output naar de console.")

    args = parser.parse_args()

    if args.quiet:
        sys.stdout = open(os.devnull, 'w')

    use_csv = args.csv or not (args.csv or args.db)
    use_db = args.db or not (args.csv or args.db)

    print(f"\n{TerminalColor.BLUE}+========================+\n| ╔╗ ╦  ╦ ╦╔═╗╔╗ ╦╦╔═╔═╗ |\n| ╠╩╗║  ║ ║║╣ ╠╩╗║╠╩╗║╣  |\n| ╚═╝╩═╝╚═╝╚═╝╚═╝╩╩ ╩╚═╝ |\n+========================+{TerminalColor.RESET}\n")
    print(f"{TerminalColor.BLUE}[INFO]{TerminalColor.RESET} Script gestart met interval van {args.interval} seconden.")
    
    if use_db:
        initialize_database()

    previous_results = []
    next_run_time = time.time()

    try:
        while True:
            current_time_str = datetime.now().strftime('%H:%M:%S')
            
            print(f"\n{TerminalColor.BOLD}========================================================={TerminalColor.RESET}")
            print(f"{TerminalColor.YELLOW}[{current_time_str}]{TerminalColor.RESET} Data ophalen bij Blue-bike...")
            
            current_results = fetch_bluebike_stations()
            
            if current_results:
                if args.verbose:
                    print_station_differences(previous_results, current_results)

                if use_csv:
                    save_stations_to_csv(current_results)
                if use_db:
                    save_stations_to_database(current_results)
                
                previous_results = current_results
            else:
                print(f"{TerminalColor.RED}[FOUT]{TerminalColor.RESET} Geen resultaten ontvangen.")

            next_run_time += args.interval
            sleep_duration = next_run_time - time.time()
            
            if sleep_duration > 0:
                print(f"{TerminalColor.BLUE}[INFO]{TerminalColor.RESET} Wachten voor {round(sleep_duration, 2)} seconden...")
                print(f"{TerminalColor.BOLD}========================================================={TerminalColor.RESET}")
                sys.stdout.flush()
                time.sleep(sleep_duration)
            else:
                print(f"{TerminalColor.YELLOW}[WAARSCHUWING]{TerminalColor.RESET} Achterstand gedetecteerd. Verdergaan...")
                print(f"{TerminalColor.BOLD}========================================================={TerminalColor.RESET}")
                sys.stdout.flush()
                next_run_time = time.time() 
            
    except KeyboardInterrupt:
        print(f"\n{TerminalColor.YELLOW}[INFO]{TerminalColor.RESET} Script gestopt door gebruiker.")