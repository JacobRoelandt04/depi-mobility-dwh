import requests
import csv
import os
import argparse
import sys
import re
from pyprojroot import here
from datetime import datetime
from util import log_message, print_banner, print_seperator, print_station_differences, Color

URL_I_JSON_WEBSITE_LOCATIONS = "https://api.blue-bike.be/v4/location/website"
URL_I_JSON_PUBLIC_LOCATIONS = "https://api.blue-bike.be/pub/location"
URL_I_JSON_WP_LOCATIONS = "https://blue-bike.be/wp-json/v1/location"

ROOT_DIR = here()
FILE_I_CSV_DIM_LOCATION =               ROOT_DIR / "data" / "DimLocation.csv"
FILE_O_CSV_DIM_BLUEBIKE_STATION =       ROOT_DIR / "data" / "bluebike" / "DimBlueBikeStation.csv"
FILE_O_CSV_FACT_BLUEBIKE_AVAILABILITY = ROOT_DIR / "data" / "bluebike" / "FactBlueBikeAvailability.csv"
FILE_IO_CSV_LATEST_BLUEBIKE_DATA =      ROOT_DIR / "data" / "bluebike" / "LatestBlueBikeData.csv"

# Zipcode in address string, uithalen met regex
def extract_zipcode_from_address(address):
    if isinstance(address, str):
        matches = re.findall(r'\b[1-9][0-9]{3}\b', address)
        return matches[-1] if matches else ""
    return ""

# Rate is een string als "x,xx euro", alleen getallen overhouden met regex
def extract_rate(rate_string):
    match = re.search(r'([\d,.]+)', str(rate_string))
    return float(match.group(1).replace(',', '.')) if match else 0.0

# Algemene fetch helperfunctie
def fetch_json_data(url):
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    payload = response.json()
    return payload.get('data', []) if isinstance(payload, dict) else payload

# LocationKey (prehashed) wordt uit DimLocation.csv gehaald
def load_dim_location(csv_path):
    location_dict = {}
    try:
        with open(csv_path, mode='r', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            for row in reader:
                zipcode = str(row['Zipcode']).strip()
                location_dict[zipcode] = row.get('LocationKey')
    except Exception as error:
        log_message(f"Fout bij het lezen van DimLocation.csv: {error}", "FOUT")
    log_message(f"{csv_path.name} succesvol uitgelezen", "SUCCES")
    return location_dict

# Alle endpoint gebruiken voor alle nodige data op te halen. Wordt opgeslagen in een lijst
def fetch_and_process_stations():
    try:
        website_data = fetch_json_data(URL_I_JSON_WEBSITE_LOCATIONS)
        public_data = {str(st.get('id', st.get('station_id', ''))): st for st in fetch_json_data(URL_I_JSON_PUBLIC_LOCATIONS)}
        wp_data = {str(st.get('id', st.get('station_id', ''))): st for st in fetch_json_data(URL_I_JSON_WP_LOCATIONS)}

        processed_stations = []
        current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        skipped_test = []
        for station in website_data:
            station_id = str(station.get('id', station.get('station_id', '')))
            if not station_id: continue
            station_name = station.get('name', f"Onbekend (ID: {station_id})")
            address = station.get('address', '')
            zipcode = extract_zipcode_from_address(address)
            if zipcode == "9999" or "test" in station_name.lower():
                skipped_test.append(f"{station_name} (zipcode={zipcode!r})")
                continue
            latitude = station.get('latitude', station.get('lat', ''))
            longitude = station.get('longitude', station.get('lon', ''))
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
        if skipped_test:
            log_message(f"{len(skipped_test)} teststation(s) genegeerd: {', '.join(skipped_test)}", "WAARSCHUWING")
        log_message(f"Aantal stations", "RESULTAAT", result=len(processed_stations), result_spacing=18)

        return processed_stations

    except requests.exceptions.HTTPError as error:
        error_msg = "Toegang geweigerd (401)" if error.response.status_code == 401 else "HTTP fout"
        log_message(f"{error_msg}: {error}", "FOUT")
        return []
    except Exception as error:
        log_message(f"Data ophalen mislukt: {error}", "FOUT")
        return []

# Dimensie csv overschrijven in elke omstandigheid
def export_dim_bluebike(stations):
    try:
        rows = []
        missing = []
        for st in stations:
            location_key = LocationKeys.get(st['zipcode'])
            if location_key is None:
                missing.append(f"{st['name']} (zipcode={st['zipcode']!r})")
                continue
            rows.append([st['id'], st['name'], st['address'], st['latitude'], st['longitude'], st['capacity'], st['min_rate'], st['min_rate_ebike'], location_key])
        with open(FILE_O_CSV_DIM_BLUEBIKE_STATION, mode='w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(["BlueBikeStationKey", "Name", "Address", "Latitude", "Longitude", "Capacity", "MinRate", "MinRateEbike", "LocationKey"])
            writer.writerows(rows)
        if missing:
            log_message(f"{len(missing)} station(s) overgeslagen, zipcode niet in DimLocation: {', '.join(missing)}", "WAARSCHUWING")
        log_message("DimBlueBikeStation.csv bijgewerkt", "SUCCES")
    except Exception as error:
        log_message(f"Schrijven naar DimBlueBikeStation.csv mislukt: {error}", "FOUT")

# Fact csv appenden in elke omstandigheid, dubbele data is onmogelijk door de aard van de data (tijdkey)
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
        log_message("FactBlueBikeAvailability.csv bijgewerkt", "SUCCES")
    except Exception as error:
        log_message(f"Schrijven naar FactBlueBikeAvailability.csv mislukt: {error}", "FOUT")

# json cache voor verbose mode, verder geen nut 
def export_latest_bluebike_cache(stations):
    try:
        with open(FILE_IO_CSV_LATEST_BLUEBIKE_DATA, mode='w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(["StationID", "Name", "Capacity", "AvailableBikes", "AvailableEBikes", "RentedBikes"])
            for st in stations:
                writer.writerow([st['id'], st['name'], st['capacity'], st['bikes_available'], st['e_bikes_available'], st['bikes_in_use']])
        log_message("LatestBlueBikeData.csv cache bijgewerkt", "SUCCES")
    except Exception as error:
        log_message(f"Schrijven naar LatestBlueBikeData.csv mislukt: {error}", "FOUT")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        usage=f"python bluebike.py {Color.RESET}[{Color.CYAN}Options{Color.RESET}]",
        description=f"{Color.BLUE}Blue-bike Scraper{Color.RESET}: Haal station-data op en sla op in CSV formaat.",
    )
    
    parser.add_argument("-v", "--verbose", action="store_true", help="toon verschillen met vorige meting.")
    parser.add_argument("-q", "--quiet", action="store_true", help="onderdruk alle output naar de console.")

    args = parser.parse_args()

    log_dir = ROOT_DIR / "logs" / "bluebike"
    log_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%d-%m-%Y_%H-%M")
    log_file_path = log_dir / f"bluebike_{timestamp}.log"

    log_file = open(log_file_path, 'w', encoding='utf-8')

    class Logger:
        def __init__(self, terminal, log_file):
            self.terminal = terminal
            self.log_file = log_file
            self.ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')

        def write(self, obj):
            if self.terminal:
                self.terminal.write(obj)
                self.terminal.flush()
            if self.log_file:
                clean_obj = self.ansi_escape.sub('', obj)
                self.log_file.write(clean_obj)
                self.log_file.flush()

        def flush(self):
            if self.terminal:
                self.terminal.flush()
            if self.log_file:
                self.log_file.flush()

        def __getattr__(self, attr):
            if self.terminal:
                return getattr(self.terminal, attr)
            return getattr(self.log_file, attr)

    terminal_out = None if args.quiet else sys.stdout
    terminal_err = None if args.quiet else sys.stderr

    sys.stdout = Logger(terminal_out, log_file)
    sys.stderr = Logger(terminal_err, log_file)

    log_files = sorted(log_dir.glob("bluebike_*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old_log in log_files[5:]:
        try:
            old_log.unlink()
        except OSError:
            pass

    print_banner("BLUEBIKE")
    
    try:
        print_seperator("=", 70)

        log_message("Data ophalen bij Blue-Bike...", "TIJD")
        current_results = fetch_and_process_stations()

        log_message(f"LocationKeys lezen uit {FILE_I_CSV_DIM_LOCATION.name}...", "INFO")
        LocationKeys = load_dim_location(FILE_I_CSV_DIM_LOCATION)

        if current_results:
            if args.verbose:
                print_station_differences(current_results, FILE_IO_CSV_LATEST_BLUEBIKE_DATA)
            export_dim_bluebike(current_results)
            export_fact_bluebike(current_results)
            export_latest_bluebike_cache(current_results)
        else:
            log_message("Geen resultaten ontvangen", "FOUT")
            
        print_seperator("=", 70)

        sys.stdout.flush()
            
    except KeyboardInterrupt:
        log_message("Script gestopt door gebruiker", "INFO")