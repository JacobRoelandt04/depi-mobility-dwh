import requests
import csv
import time
import os
import argparse
import sys
import re
from datetime import datetime

class Color:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    PURPLE = '\033[95m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

URL_I_JSON_WEBSITE_LOCATIONS = "https://api.blue-bike.be/v4/location/website"
URL_I_JSON_PUBLIC_LOCATIONS = "https://api.blue-bike.be/pub/location"
URL_I_JSON_WP_LOCATIONS = "https://blue-bike.be/wp-json/v1/location"

FILE_I_CSV_DIM_LOCATION = os.path.join(project_root, "data", "DimLocation.csv")
FILE_O_CSV_DIM_BLUEBIKE_STATION = os.path.join(project_root, "data", "bluebike", "DimBlueBikeStation.csv")
FILE_O_CSV_FACT_BLUEBIKE_AVAILABILITY = os.path.join(project_root, "data", "bluebike", "FactBlueBikeAvailability.csv")
FILE_IO_CSV_LATEST_BLUEBIKE_DATA = os.path.join(project_root, "data", "bluebike", "LatestBlueBikeData.csv")

def extract_zipcode_from_address(address):
    if isinstance(address, str):
        matches = re.findall(r'\b[1-9][0-9]{3}\b', address)
        return matches[-1] if matches else ""
    return ""

def extract_rate(rate_string):
    match = re.search(r'([\d,.]+)', str(rate_string))
    return float(match.group(1).replace(',', '.')) if match else 0.0

def fetch_json_data(url):
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    payload = response.json()
    return payload.get('data', []) if isinstance(payload, dict) else payload

def load_dim_location(csv_path):
    """DimLocation.csv gebruikt voor LocationKey te achterhalen."""
    location_dict = {}
    try:
        with open(csv_path, mode='r', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            for row in reader:
                # zipcode is gekend, dus LocationKey kan door dictionary lookup worden gevonden.
                zipcode = str(row['Zipcode']).strip()
                location_dict[zipcode] = row.get('LocationKey')
                
    except Exception as error:
        print(f"{Color.RED}[FOUT]{Color.RESET} Fout bij het lezen van DimLocation.csv: {error}")
    return location_dict

def fetch_and_process_stations():
    """Alle nodige data ophalen van de verschillende endpoints, samenvoegen tot 1 lijst van stations met alle relevante info."""
    try:
        start_time = time.time()
        
        website_data = fetch_json_data(URL_I_JSON_WEBSITE_LOCATIONS)
        public_data = {str(st.get('id', st.get('station_id', ''))): st for st in fetch_json_data(URL_I_JSON_PUBLIC_LOCATIONS)}
        wp_data = {str(st.get('id', st.get('station_id', ''))): st for st in fetch_json_data(URL_I_JSON_WP_LOCATIONS)}

        processed_stations = []
        current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        for station in website_data:
            # Website data (bikes_available kon ook uit public data komen, maar website data geeft ook ebikes beschikbaarheid, dus die als primaire bron voor beide)
            station_id = str(station.get('id', station.get('station_id', '')))
            if not station_id: continue
            station_name = station.get('name', f"Onbekend (ID: {station_id})")
            address = station.get('address', '')
            zipcode = extract_zipcode_from_address(address)            
            latitude = station.get('latitude', station.get('lat', ''))
            longitude = station.get('longitude', station.get('lon', ''))
            capacity = int(station.get('max_capacity', 0))
            bikes_available = int(station.get('total_bikes_available', 0))
            e_bikes_available = int(station.get('e_bikes_available', 0))

            # Public data (enigste bron voor bikes_in_use)
            bikes_in_use = int(public_data.get(station_id, {}).get('bikes_in_use', 0))

            # WP data (rates)
            wp_station = wp_data.get(station_id, {})
            wp_details_main = wp_station.get('details', {}) if isinstance(wp_station.get('details'), dict) else {}
            wp_lang = wp_details_main.get('nl', {}) if isinstance(wp_details_main.get('nl'), dict) else {}
            wp_details = wp_lang.get('details', {}) if isinstance(wp_lang.get('details'), dict) else {}
            min_rate = extract_rate(wp_details.get('min_rate', '')) if isinstance(wp_details, dict) else 0.0
            min_rate_ebike = extract_rate(wp_details.get('min_rate_ebike', '')) if isinstance(wp_details, dict) else 0.0

            # Alles samenvoegen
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

def print_station_differences(current_stations):
    """Enkel in verbose modus. Heeft verder geen functionele bijdrage."""
    previous_dict = {}
    
    if os.path.isfile(FILE_IO_CSV_LATEST_BLUEBIKE_DATA):
        try:
            with open(FILE_IO_CSV_LATEST_BLUEBIKE_DATA, mode='r', encoding='utf-8') as file:
                reader = csv.DictReader(file)
                for row in reader:
                    station_id = row.get("StationID")
                    if station_id:
                        previous_dict[station_id] = {
                            'bikes_available': int(row.get("AvailableBikes", 0)),
                            'capacity': int(row.get("Capacity", 0))
                        }
        except Exception as error:
            print(f"{Color.RED}[FOUT]{Color.RESET} Fout bij het inlezen van de vorige data (LatestBlueBikeData.csv): {error}")

    changes_data = []
    
    for current in current_stations:
        station_id = current['id']
        name = current['name']
        new_count = current['bikes_available']
        capacity = current['capacity']
        
        if station_id in previous_dict:
            old_count = previous_dict[station_id]['bikes_available']
            diff = new_count - old_count
            
            if diff > 0:
                changes_data.append((name, '+', Color.GREEN, f"+{diff:<2} | {old_count:>3} / {capacity:<3} -> {new_count:>3} / {capacity:<3}"))
            elif diff < 0:
                changes_data.append((name, '-', Color.RED, f"+{diff:<2} | {old_count:>3} / {capacity:<3} -> {new_count:>3} / {capacity:<3}"))
        else:
            changes_data.append((name, '?', Color.CYAN, f"Nieuw station ({new_count:>3} fietsen / max {capacity:>3})"))
            
    changes_data.sort(key=lambda x: x[0].lower())
    
    if changes_data:
        max_name_len = max(len(item[0]) for item in changes_data) if changes_data else 20
        
        print(f"{Color.BOLD}------------------------------------ WIJZIGINGEN ------------------------------------{Color.RESET}")
        for name, prefix, color, values_str in changes_data:
            print(f"{color}{prefix} {name:<{max_name_len}} :{Color.RESET} {color}{values_str}{Color.RESET}")
            
    total_available = sum(st['bikes_available'] for st in current_stations)
    total_in_use = sum(st['bikes_in_use'] for st in current_stations)
    total_capacity = sum(st['capacity'] for st in current_stations)

    print(f"{Color.BOLD}------------------------------------- TOTALEN ---------------------------------------{Color.RESET}")
    print(f" {Color.GREEN}{'Beschikbare fietsen':<20}{Color.RESET}: {total_available}")
    print(f" {Color.RED}{'Gebruikte fietsen':<20}{Color.RESET}: {total_in_use}")
    print(f" {Color.BLUE}{'Inzetbare fietsen':<20}{Color.RESET}: {total_available + total_in_use}")
    print(f" {Color.PURPLE}{'Totale capaciteit':<20}{Color.RESET}: {total_capacity}")
    print(f"{Color.BOLD}-------------------------------------------------------------------------------------{Color.RESET}")

def export_dim_bluebike(stations, location_keys):
    file_exists = os.path.isfile(FILE_O_CSV_DIM_BLUEBIKE_STATION)
    try:
        with open(FILE_O_CSV_DIM_BLUEBIKE_STATION, mode='w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            if not file_exists:
                writer.writerow(["BlueBikeStationKey", "Name", "Address", "Latitude", "Longitude", "Capacity", "MinRate", "MinRateEbike", "LocationKey"])

            writer.writerows([[st['id'], st['name'], st['address'], st['latitude'], st['longitude'], st['capacity'], st['min_rate'], st['min_rate_ebike'], LocationKeys[st['zipcode']]] for st in stations])
        print(f"{Color.GREEN}[SUCCES]{Color.RESET} DimBlueBikeStation.csv bijgewerkt.")
    except Exception as error:
        print(f"{Color.RED}[FOUT]{Color.RESET} Schrijven naar DimBlueBikeStation.csv mislukt: {error}")

def export_fact_bluebike(stations):
    file_exists = os.path.isfile(FILE_O_CSV_FACT_BLUEBIKE_AVAILABILITY)
    try:
        with open(FILE_O_CSV_FACT_BLUEBIKE_AVAILABILITY, mode='a', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            if not file_exists:
                writer.writerow(["BlueBikeStationKey", "DateKey", "TimeKey", "AvailableBikes", "AvailableEBikes", "RentedBikes"])
            for st in stations:
                dt = datetime.strptime(st['timestamp'], "%Y-%m-%d %H:%M:%S")
                date_key = int(dt.strftime("%Y%m%d"))
                time_key = int(dt.strftime("%H%M00"))
                writer.writerow([st['id'], date_key, time_key, st['bikes_available'], st['e_bikes_available'], st['bikes_in_use']])
        print(f"{Color.GREEN}[SUCCES]{Color.RESET} FactBlueBikeAvailability.csv bijgewerkt.")
    except Exception as error:
        print(f"{Color.RED}[FOUT]{Color.RESET} Schrijven naar FactBlueBikeAvailability.csv mislukt: {error}")

def export_latest_bluebike_cache(stations):
    """Nodig voor print_station_differences()."""
    try:
        with open(FILE_IO_CSV_LATEST_BLUEBIKE_DATA, mode='w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(["StationID", "Name", "Capacity", "AvailableBikes", "AvailableEBikes", "RentedBikes"])
            for st in stations:
                writer.writerow([st['id'], st['name'], st['capacity'], st['bikes_available'], st['e_bikes_available'], st['bikes_in_use']])
        print(f"{Color.GREEN}[SUCCES]{Color.RESET} LatestBlueBikeData.csv cache bijgewerkt.")
    except Exception as error:
        print(f"{Color.RED}[FOUT]{Color.RESET} Schrijven naar LatestBlueBikeData.csv mislukt: {error}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        usage=f"python bluebike.py {Color.RESET}[{Color.CYAN}Options{Color.RESET}]",
        description=f"{Color.BLUE}Blue-bike Scraper{Color.RESET}: Haal station-data op en sla op in CSV formaat.",
    )
    
    parser.add_argument("-v", "--verbose", action="store_true", help="toon verschillen met vorige meting.")
    parser.add_argument("-q", "--quiet", action="store_true", help="onderdruk alle output naar de console.")

    args = parser.parse_args()

    if args.quiet:
        sys.stdout = open(os.devnull, 'w')

    print(f"\n{Color.BLUE}+========================+\n| ╔╗ ╦  ╦ ╦╔═╗╔╗ ╦╦╔═╔═╗ |\n| ╠╩╗║  ║ ║║╣ ╠╩╗║╠╩╗║╣  |\n| ╚═╝╩═╝╚═╝╚═╝╚═╝╩╩ ╩╚═╝ |\n+========================+{Color.RESET}\n")
    
    try:
        print(f"{Color.BOLD}====================================================================================={Color.RESET}")
        print(f"{Color.YELLOW}[{datetime.now().strftime('%H:%M:%S')}]{Color.RESET} Data ophalen bij Blue-bike...")
        
        current_results = fetch_and_process_stations()
        LocationKeys = load_dim_location(FILE_I_CSV_DIM_LOCATION)

        if current_results:
            if args.verbose:
                print_station_differences(current_results)
            export_dim_bluebike(current_results, LocationKeys)
            export_fact_bluebike(current_results)
            export_latest_bluebike_cache(current_results)
        else:
            print(f"{Color.RED}[FOUT]{Color.RESET} Geen resultaten ontvangen.")
            
        print(f"{Color.BOLD}====================================================================================={Color.RESET}")
        sys.stdout.flush()
            
    except KeyboardInterrupt:
        print(f"\n{Color.BLUE}[INFO]{Color.RESET} Script gestopt door gebruiker.")