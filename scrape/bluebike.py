import requests
import csv
import time
import sqlite3
import os
import argparse
import sys
import re
from datetime import datetime
import mysql.connector
from dotenv import load_dotenv

huidige_map = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(huidige_map)
etl_map = os.path.join(project_root, 'dwh', 'etl-mariadb')
sys.path.insert(0, etl_map)
from DimLocation_interface import DimLocationInterface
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

URL_WEBSITE_LOCATIONS = "https://api.blue-bike.be/v4/location/website"
URL_PUBLIC_LOCATIONS = "https://api.blue-bike.be/pub/location"
URL_WP_LOCATIONS = "https://blue-bike.be/wp-json/v1/location"

FILE_CSV_DIMBLUEBIKESTATION = os.path.join(project_root, "data", "bluebike", "DimBlueBikeStation.csv")
FILE_CSV_FACTBLUEBIKEAVAILABILITY = os.path.join(project_root, "data", "bluebike", "FactBlueBikeAvailability.csv")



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
                matches = re.findall(r'\b[1-9][0-9]{3}\b', address)
                if matches:
                    zipcode = matches[-1]
                        
            latitude = station.get('latitude', station.get('lat', ''))
            longitude = station.get('longitude', station.get('lon', ''))
            
            if (latitude == '' or longitude == '') and isinstance(station.get('geolocation'), dict):
                latitude = station['geolocation'].get('latitude', station['geolocation'].get('lat', 0.0))
                longitude = station['geolocation'].get('longitude', station['geolocation'].get('lon', 0.0))
            
            latitude = parse_float(latitude)
            longitude = parse_float(longitude)
            
            capacity = int(station.get('max_capacity', 0))
            bikes_available = int(station.get('total_bikes_available', 0))
            e_bikes_available = int(station.get('e_bikes_available', 0))
            bikes_in_use = int(public_data.get(station_id, {}).get('bikes_in_use', 0))
            
            wp_station = wp_data.get(station_id, {})
            wp_details_main = wp_station.get('details', {}) if isinstance(wp_station.get('details'), dict) else {}
            wp_lang = wp_details_main.get('nl', {}) if isinstance(wp_details_main.get('nl'), dict) else {}
            wp_details = wp_lang.get('details', {}) if isinstance(wp_lang.get('details'), dict) else {}
            
            min_rate = extract_rate(wp_details.get('min_rate', '')) if isinstance(wp_details, dict) else 0.0
            min_rate_ebike = extract_rate(wp_details.get('min_rate_ebike', '')) if isinstance(wp_details, dict) else 0.0
            
            if bikes_available < 0 or bikes_in_use < 0:
                continue

            processed_stations.append({
                'timestamp': current_timestamp,
                'id': station_id,
                'name': station_name,
                'address': str(address).strip(),
                'zipcode': str(zipcode).strip(),
                'longitude': longitude,
                'latitude': latitude,
                'capacity': capacity,
                'bikes_available': bikes_available,
                'e_bikes_available': e_bikes_available,
                'bikes_in_use': bikes_in_use,
                'min_rate': min_rate,
                'min_rate_ebike': min_rate_ebike
            })
            
        elapsed_time = round(time.time() - start_time, 2)
        print(f"{Color.PURPLE}[SNELHEID]{Color.RESET} {len(processed_stations)} stations opgehaald in {elapsed_time} seconden.")
        return processed_stations

    except requests.exceptions.HTTPError as error:
        error_msg = "Toegang geweigerd (401)" if error.response.status_code == 401 else "HTTP fout"
        print(f"{Color.RED}[FOUT]{Color.RESET} {error_msg}: {error}")
        return []
    except Exception as error:
        print(f"{Color.RED}[FOUT]{Color.RESET} data ophalen mislukt: {error}")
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
                changes.append((name, f"{Color.GREEN}+ {name}: {old_count} -> {new_count} (Beschikbaar: +{diff} / {capacity}){Color.RESET}"))
            elif diff < 0:
                changes.append((name, f"{Color.RED}- {name}: {old_count} -> {new_count} (Beschikbaar: {diff} / {capacity}){Color.RESET}"))
        else:
            changes.append((name, f"{Color.CYAN}? Nieuw station: {name} ({new_count} fietsen / max {capacity}){Color.RESET}"))
            
    changes.sort(key=lambda x: x[0].lower())
    
    print(f"{Color.BOLD}---------------------- WIJZIGINGEN ----------------------{Color.RESET}")
    if changes:
        for _, change_str in changes:
            print(change_str)
    else:
        print(f"{Color.CYAN}{'Geen wijzigingen.' if previous_dict else 'Eerste meting: geen wijzigingen.'}{Color.RESET}")
            
    total_available = sum(st['bikes_available'] for st in current_stations)
    total_in_use = sum(st['bikes_in_use'] for st in current_stations)
    total_capacity = sum(st['capacity'] for st in current_stations)

    print(f"{Color.BOLD}----------------------- TOTALEN -------------------------{Color.RESET}")
    print(f" {Color.GREEN}Beschikbaar:             {Color.RESET} {total_available}")
    print(f" {Color.RED}Fietsen in gebruik:      {Color.RESET} {total_in_use}")
    print(f" {Color.BLUE}Totale inzetbare fietsen:{Color.RESET} {total_available + total_in_use}")
    print(f" {Color.PURPLE}Maximale capaciteit:     {Color.RESET} {total_capacity}")
    print(f"{Color.BOLD}---------------------------------------------------------{Color.RESET}")

def write_to_DimBlueBikeStation_CSV(stations):
    file_exists = os.path.isfile(FILE_CSV_DIMBLUEBIKESTATION)
    try:
        with open(FILE_CSV_DIMBLUEBIKESTATION, mode='a', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            if not file_exists:
                writer.writerow(["BlueBikeStationKey", "Name", "Address", "Latitude", "Longitude", "Capacity", "MinRate", "MinRateEbike", "LocationKey"])

            alle_postcodes = [st['zipcode'] for st in stations if st['zipcode']]

            load_dotenv()
            dwh_interface = DimLocationInterface(
                host=os.getenv("DB_HOST", "localhost"),
                port=3306,
                user=os.getenv("DB_USER"),
                password=os.getenv("DB_PASS"),
                database=os.getenv("DB_NAME")
            )

            LocationKeys = dwh_interface.get_location_keys_by_zipcodes(alle_postcodes)
            print(LocationKeys)
            writer.writerows([[st['id'], st['name'], st['address'], st['latitude'], st['longitude'], st['capacity'], st['min_rate'], st['min_rate_ebike'], LocationKeys['Zipcode']] for st in stations])
        print(f"{Color.GREEN}[SUCCES]{Color.RESET} Dimension CSV bijgewerkt.")
    except Exception as error:
        print(f"{Color.RED}[FOUT]{Color.RESET} Schrijven CSV mislukt: {error}")

def write_to_FactBlueBikeAvailability_CSV(stations):
    file_exists = os.path.isfile(FILE_CSV_FACTBLUEBIKEAVAILABILITY)
    try:
        with open(FILE_CSV_FACTBLUEBIKEAVAILABILITY, mode='a', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            if not file_exists:
                writer.writerow(["BlueBikeStationKey", "DateKey", "TimeKey", "AvailableBikes", "AvailableEBikes", "RentedBikes"])
            for st in stations:
                dt = datetime.strptime(st['timestamp'], "%Y-%m-%d %H:%M:%S")
                date_key = int(dt.strftime("%Y%m%d"))
                time_key = int(dt.strftime("%H%M00"))
                writer.writerow([st['id'], date_key, time_key, st['bikes_available'], st['e_bikes_available'], st['bikes_in_use']])
        print(f"{Color.GREEN}[SUCCES]{Color.RESET} Fact CSV bijgewerkt.")
    except Exception as error:
        print(f"{Color.RED}[FOUT]{Color.RESET} Schrijven CSV mislukt: {error}")

# Verplaatsen naar etl
def write_to_dwh(stations):
    load_dotenv()
    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASS"),
            database=os.getenv("DB_NAME")
        )
        cursor = connection.cursor()

        alle_postcodes = [st['zipcode'] for st in stations if st['zipcode']]
        
        location_map = get_location_keys(alle_postcodes, cursor)

        query_station = """
            INSERT INTO DimBlueBikeStation (BlueBikeStationKey, Name, Address, Latitude, Longitude, Capacity, MinRate, MinRateEbike, LocationKey) 
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE 
            Name=VALUES(Name), Capacity=VALUES(Capacity), Address=VALUES(Address), LocationKey=VALUES(LocationKey)
        """

        query_fact = """
            INSERT INTO FactBlueBikeAvailability (BlueBikeStationKey, DateKey, TimeKey, AvailableBikes, AvailableEBikes, RentedBikes)
            VALUES (%s, %s, %s, %s, %s, %s)
        """

        for st in stations:
            loc_key = location_map.get(st['zipcode'])

            dt = datetime.strptime(st['timestamp'], "%Y-%m-%d %H:%M:%S")
            date_key = int(dt.strftime("%Y%m%d"))
            time_key = int(dt.strftime("%H%M00"))
            address_val = st.get('address', '') 

            cursor.execute(query_station, (
                st['id'], 
                st['name'], 
                address_val, 
                st['latitude'], 
                st['longitude'], 
                st['capacity'], 
                st['min_rate'], 
                st['min_rate_ebike'], 
                loc_key
            ))
            
            cursor.execute(query_fact, (
                st['id'], 
                date_key, 
                time_key, 
                st['bikes_available'], 
                st['e_bikes_available'], 
                st['bikes_in_use']
            ))

        connection.commit()
        cursor.close()
        connection.close()
        print(f"{Color.GREEN}[SUCCES]{Color.RESET} Data Warehouse (MariaDB) bijgewerkt.")

    except mysql.connector.Error as error:
        print(f"{Color.RED}[FOUT]{Color.RESET} Schrijven naar Data Warehouse mislukt: {error}")
    except Exception as error:
        print(f"{Color.RED}[FOUT]{Color.RESET} Onverwachte fout bij DWH connectie: {error}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        usage=f"python bluebike.py {Color.RESET}[{Color.CYAN}Options{Color.RESET}]",
        description=f"{Color.BLUE}Blue-bike Scraper{Color.RESET}: Haal station-data op en sla op in CSV formaat.",
    )
    
    parser.add_argument("-v", "--verbose", action="store_true", help="toon verschillen met vorige meting.")
    parser.add_argument("-i", "--interval", type=int, default=300, help="interval tussen updates, in seconden (default: 300).")
    parser.add_argument("-q", "--quiet", action="store_true", help="onderdruk alle output naar de console.")
    parser.add_argument("-s", "--single-run", action="store_true", help="voer het script slechts één keer uit en stop daarna.")

    args = parser.parse_args()

    if args.quiet:
        sys.stdout = open(os.devnull, 'w')

    print(f"\n{Color.BLUE}+========================+\n| ╔╗ ╦  ╦ ╦╔═╗╔╗ ╦╦╔═╔═╗ |\n| ╠╩╗║  ║ ║║╣ ╠╩╗║╠╩╗║╣  |\n| ╚═╝╩═╝╚═╝╚═╝╚═╝╩╩ ╩╚═╝ |\n+========================+{Color.RESET}\n")
    if args.single_run:
        print(f"{Color.BLUE}[INFO]{Color.RESET} Single-run actief.\n")
    print(f"{Color.BLUE}[INFO]{Color.RESET} Script gestart met interval van {args.interval} seconden.")
    
    previous_results = []
    next_run_time = time.time()

    # Main Loop
    try:
        while True: 
            current_time_str = datetime.now().strftime('%H:%M:%S')
            
            print(f"\n{Color.BOLD}========================================================={Color.RESET}")
            print(f"{Color.YELLOW}[{current_time_str}]{Color.RESET} Data ophalen bij Blue-bike...")
            
            current_results = fetch_bluebike_stations()
            
            if current_results:
                if args.verbose and not args.single_run:
                    print_station_differences(previous_results, current_results)
                    previous_results = current_results
                write_to_DimBlueBikeStation_CSV(current_results)
                write_to_FactBlueBikeAvailability_CSV(current_results)
            else:
                print(f"{Color.RED}[FOUT]{Color.RESET} Geen resultaten ontvangen.")

            if not args.single_run:
                next_run_time += args.interval
                sleep_duration = next_run_time - time.time()
                
                if sleep_duration > 0:
                    print(f"{Color.BLUE}[INFO]{Color.RESET} Wachten voor {round(sleep_duration, 2)} seconden...")
                    print(f"{Color.BOLD}========================================================={Color.RESET}")
                    sys.stdout.flush()
                    time.sleep(sleep_duration)
                else:
                    print(f"{Color.YELLOW}[WAARSCHUWING]{Color.RESET} Achterstand gedetecteerd. Verdergaan...")
                    print(f"{Color.BOLD}========================================================={Color.RESET}")
                    sys.stdout.flush()
                    next_run_time = time.time()
            else:
                print(f"{Color.BLUE}[INFO]{Color.RESET} Single-run: script beëindigd.")
                break
            
    except KeyboardInterrupt:
        print(f"\n{Color.YELLOW}[INFO]{Color.RESET} Script gestopt door gebruiker.")