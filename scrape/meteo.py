import os
import io
import re
import sys
import pandas as pd
import requests
import argparse
import urllib3
from pyprojroot import here
from datetime import datetime, timedelta
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter
from util import log_message, print_seperator, print_banner, Color

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ROOT_DIR = here()
FILE_O_CSV_WEERDATA = ROOT_DIR / "data" / "weerdata" / "weerdata.csv"

RESTULTAAT_SPACING = 20

def fetch_weather_data(days=7):
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    start_date = today - timedelta(days=days)
    end_date = today - timedelta(days=1) + timedelta(hours=23, minutes=59, seconds=59)

    start_str = start_date.strftime('%Y-%m-%dT%H:%M:%SZ')
    end_str = end_date.strftime('%Y-%m-%dT%H:%M:%SZ')

    start_str_log = start_date.strftime('%d-%m-%Y')
    end_str_log = end_date.strftime('%d-%m-%Y')
    log_message(f"Ophalen weerdata tussen [{start_str_log}] en [{end_str_log}]...", "INFO")
    
    base_url = "https://opendata.meteo.be/service/ows"
    #Bounding Box over België, anders ongewenster resultaten
    bbox = "BBOX(the_geom,3.074,49.620,6.073,51.348,'EPSG:4326')"
    cql_filter = f"({bbox}) AND (timestamp DURING {start_str}/{end_str})"
    
    params = {
        "service": "wfs",
        "version": "2.0.0",
        "request": "getFeature",
        "typeNames": "aws:aws_1day",
        "outputFormat": "csv",
        "CQL_FILTER": cql_filter
    }
    
    try:
        response = requests.get(base_url, params=params, verify=False, timeout=60)
        
        if response.status_code == 500:
            log_message("KMI Server Error (HTTP 500)", "FOUT")
            return None
            
        response.raise_for_status()
        
        if response.text.strip().startswith("<?xml"):
            log_message("KMI Server retourneert een XML fout", "FOUT")
            return None
            
        df = pd.read_csv(io.StringIO(response.text))
        
    except requests.exceptions.RequestException as e:
        log_message(f"API Verzoek mislukt: {e}", "FOUT")
        return None
    except pd.errors.EmptyDataError:
        log_message("Geen weerdata gevonden", "FOUT")
        return None

    log_message("Weerdata opgehaald", "SUCCES")
    log_message("Gevonden rijen", "RESULTAAT", result=len(df), result_spacing=RESTULTAAT_SPACING)
    
    if 'the_geom' not in df.columns or 'code' not in df.columns:
        log_message("Benodigde kolommen missen in de data.", "FOUT")
        return None

    coords = df['the_geom'].str.extract(r'POINT\s*\(([-\d\.]+)\s+([-\d\.]+)\)')
    df['Latitude'] = coords[0].astype(float)
    df['Longitude'] = coords[1].astype(float)
    
    return df

def extract_unique_stations(df):
    log_message("Stations filteren...", "INFO")
    unique_stations = df[['code', 'Latitude', 'Longitude']].drop_duplicates().copy()
    log_message("Unieke stations", "RESULTAAT", result=len(unique_stations), result_spacing=RESTULTAAT_SPACING, newline_append=1)
    return unique_stations

# Altitude komt niet mee met de data, moet worden achterhaald obv lat en lon
def fetch_altitudes(unique_stations):
    log_message("Altitude ophalen...", "INFO")
    lats = unique_stations['Latitude'].tolist()
    lons = unique_stations['Longitude'].tolist()
    
    altitudes = []
    # in groepen van 40 sturen om API niet te overbelasten of IP banned te worden
    # bij nader inzien zijn er maar 14 stations, maar het werkt nu, dus pas ik niets aan...
    for i in range(0, len(lats), 40):
        chunk_lats = lats[i:i+40]
        chunk_lons = lons[i:i+40]
        try:
            elev_url = f"https://api.open-meteo.com/v1/elevation?latitude={','.join(map(str, chunk_lats))}&longitude={','.join(map(str, chunk_lons))}"
            res = requests.get(elev_url, timeout=15).json()
            if 'elevation' in res:
                altitudes.extend(res['elevation'])
            else:
                altitudes.extend([None] * len(chunk_lats))
        except Exception as e:
            log_message(f"Kon chunk niet ophalen: {e}", "FOUT")
            altitudes.extend([None] * len(chunk_lats))
            
    unique_stations['Altitude'] = altitudes
    log_message("Altitudes gevonden", "RESULTAAT", result_spacing=RESTULTAAT_SPACING, result=len(altitudes))

    if len(altitudes) == len(unique_stations):
        log_message("Alle altitudes gevonden", "SUCCES", newline_append=1)
    else:
        log_message(f"Er zijn voor {len(unique_stations) - len(altitudes)} stations geen altitude gevonden!", "WAARSCHUWING", newline_append=1)
        
    return unique_stations

# Zipcodes achterhalen via Nominatim. Nodig voor LocationKey tekunnen koppelen
def fetch_zipcodes(unique_stations):
    log_message("Postcodes ophalen...", "INFO")
    geolocator = Nominatim(user_agent="dwh_vlaanderen_meteo_scraper_v3")
    reverse = RateLimiter(geolocator.reverse, min_delay_seconds=1.2)

    zipcodes = []
    total_stations = len(unique_stations)
    
    for index, row in enumerate(unique_stations.itertuples(), 1):
        try:
            log_message("Voortgang...", "VOORTGANG", current=index, max=total_stations)

            location = reverse((row.Latitude, row.Longitude), exactly_one=True, timeout=10)
            zipcode = None
            
            if location:
                address = location.raw.get('address', {})
                zipcode = address.get('postcode')
                
                if not zipcode:
                    match = re.search(r'\b([1-9]\d{3})\b', location.raw.get('display_name', ''))
                    if match:
                        zipcode = match.group(1)
            
            zipcodes.append(zipcode)
                
        except Exception as e:
            log_message(f"Geopy time-out of fout bij station {row.code}: {e}", "WAARSCHUWING")
            zipcodes.append(None)

    log_message(f"Postcodes gevonden", "RESULTAAT", result=len(zipcodes), result_spacing=RESTULTAAT_SPACING)

    if len(zipcodes) == total_stations:
        log_message("Alle poscodes opgehaald", "SUCCES")
    else:
        log_message(f"Er zijn voor {total_stations - len(zipcodes)} stations geen postcode gevonden!", "WAARSCHUWING")
        
    unique_stations['Zipcode'] = zipcodes
    return unique_stations

def merge_and_save_data(df, unique_stations, output_file):
    log_message("Data samenvoegen en opslaan...", "INFO")
    df_final = df.merge(unique_stations[['code', 'Altitude', 'Zipcode']], on='code', how='left')
    
    output_file.parent.mkdir(parents=True, exist_ok=True)
    
    df_final.to_csv(output_file, index=False)
    log_message(f"Bestand opgeslagen in {output_file.name}", "SUCCES")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        usage=f"python meteo.py {Color.RESET}[{Color.CYAN}Options{Color.RESET}]",
        description=f"{Color.BLUE}Weerdata Scraper{Color.RESET}: Haalt weerdata op en slaat op in CSV formaat.",
    )
    
    parser.add_argument("-q", "--quiet", action="store_true", help="onderdruk alle terminal output.")
    parser.add_argument("-d", "--days", type=int, default=7, help="het aantal dagen aan historie om op te halen.")

    args = parser.parse_args()

    import datetime
    import re

    log_dir = ROOT_DIR / "logs" / "meteo"
    log_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.datetime.now().strftime("%d-%m-%Y_%H-%M")
    log_file_path = log_dir / f"meteo_{timestamp}.log"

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

    log_files = sorted(log_dir.glob("meteo_*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old_log in log_files[5:]:
        try:
            old_log.unlink()
        except OSError:
            pass

    print_banner("METEO", color=Color.CYAN)

    print_seperator("=", 70, title="OPHALEN")
    
    weerdata_df = fetch_weather_data(days=args.days)
    
    print_seperator("-", 70, title="PIPELINE")

    if weerdata_df is not None:
        stations_df = extract_unique_stations(weerdata_df)
        stations_df = fetch_altitudes(stations_df)
        stations_df = fetch_zipcodes(stations_df)
        
        print_seperator("-", 70)

        merge_and_save_data(weerdata_df, stations_df, FILE_O_CSV_WEERDATA)

    print_seperator("=", 70)