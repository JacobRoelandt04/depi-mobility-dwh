import os
import io
import re
import sys
import pandas as pd
import requests
import argparse
import urllib3
from datetime import datetime, timedelta, timezone
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter

class Color:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    PURPLE = '\033[95m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Paden
FILE_O_CSV_WEERDATA = os.path.join(project_root, "data", "weerdata", "weerdata.csv")

def log_message(message, type="INFO", newline_prepend=0, newline_append=0):
    colors = {"INFO": Color.BLUE, "FOUT": Color.RED, "WAARSCHUWING": Color.YELLOW, "SUCCES": Color.GREEN, "RESULTAAT": Color.PURPLE}
    sys.stdout.write('\r' + ' ' * 80 + '\r')
    sys.stdout.flush()
    pre = '\n' * newline_prepend
    post = '\n' * newline_append
    color = colors.get(type, Color.RESET)
    print(f"{pre}{color}[{type}]{Color.RESET} {message}{post}")

def print_banner(color=Color.CYAN):
    print(f"\n{color}+=================+\n| ╔╦╗╔═╗╔╦╗╔═╗╔═╗ |\n| ║║║║╣  ║ ║╣ ║ ║ |\n| ╩ ╩╚═╝ ╩ ╚═╝╚═╝ |\n+=================+{Color.RESET}\n")

def scrape_and_enrich_meteo(days=7):
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)

    start_str = start_date.strftime('%Y-%m-%dT%H:%M:%SZ')
    end_str = end_date.strftime('%Y-%m-%dT%H:%M:%SZ')

    start_str_log = start_date.strftime('%d-%m-%Y - %H:%M:%S')
    end_str_log = end_date.strftime('%d-%m-%Y - %H:%M:%S')
    log_message(f"Ophalen weerdata tussen [{start_str_log}] en [{end_str_log}]...", "INFO")
    
    base_url = "https://opendata.meteo.be/service/ows"
    cql_filter = f"timestamp DURING {start_str}/{end_str}"
    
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
            return
            
        response.raise_for_status()
        
        if response.text.strip().startswith("<?xml"):
            log_message("KMI Server retourneert een XML fout", "FOUT")
            return
            
        df = pd.read_csv(io.StringIO(response.text))
        
    except requests.exceptions.RequestException as e:
        log_message(f"API Verzoek mislukt: {e}", "FOUT")
        return
    except pd.errors.EmptyDataError:
        log_message("Geen weerdata gevonden", "FOUT")
        return

    log_message("Weerdata opgehaald", "SUCCES")
    log_message(f"Gevonden rijen: {len(df)}", "RESULTAAT", 0, 1)
    
    if 'the_geom' not in df.columns:
        log_message("De kolom 'the_geom' mist in de data. Kan geen coördinaten bepalen", "FOUT")
        return

    coords = df['the_geom'].str.extract(r'POINT\s*\(([-\d\.]+)\s+([-\d\.]+)\)')
    df['Latitude'] = coords[0].astype(float)
    df['Longitude'] = coords[1].astype(float)

    log_message("Stations filteren...", "INFO")
    unique_stations = df[['FID', 'Latitude', 'Longitude']].drop_duplicates().copy()
    log_message(f"Unieke stations: {len(unique_stations)}", "RESULTAAT", 0, 1)

    log_message("Altitude ophalen via Open-Meteo...", "INFO")
    lats = unique_stations['Latitude'].tolist()
    lons = unique_stations['Longitude'].tolist()
    
    altitudes = []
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
    log_message(f"Altitudes gevonden: {len(altitudes)}", "RESULTAAT")

    if len(altitudes) == len(unique_stations):
        log_message("Alle altitudes gevonden", "SUCCES", 0, 1)
    else:
        log_message(f"Er zijn voor {len(unique_stations) - len(altitudes)} stations geen altitude gevonden!", "WAARSCHUWING", 0, 1)

    log_message("Postcodes ophalen via Geopy...", "INFO")
    geolocator = Nominatim(user_agent="dwh_vlaanderen_meteo_scraper_v3")
    reverse = RateLimiter(geolocator.reverse, min_delay_seconds=1.2)

    zipcodes = []
    total_stations = len(unique_stations)
    
    for index, row in enumerate(unique_stations.itertuples(), 1):
        try:
            sys.stdout.write(f"\r{Color.CYAN}[{index}/{total_stations}]{Color.RESET} Voortgang... ")
            sys.stdout.flush()

            location = reverse((row.Latitude, row.Longitude), exactly_one=True, timeout=10)
            zipcode = None
            
            if location:
                address = location.raw.get('address', {})
                zipcode = address.get('postcode')
                
                # Fallback
                if not zipcode:
                    match = re.search(r'\b([1-9]\d{3})\b', location.raw.get('display_name', ''))
                    if match:
                        zipcode = match.group(1)
            
            zipcodes.append(zipcode)
                
        except Exception as e:
            log_message(f"Geopy time-out of fout bij station {row.FID}: {e}", "WAARSCHUWING")
            zipcodes.append(None)

    log_message(f"Postcodes gevonden: {len(zipcodes)}", "RESULTAAT")

    if len(zipcodes) == total_stations:
        log_message("Alle poscodes opgehaald", "SUCCES", 0, 1)
    else:
        log_message(f"Er zijn voor {total_stations - len(zipcodes)} stations geen postcode gevonden!", "WAARSCHUWING", 0, 1)
    unique_stations['Zipcode'] = zipcodes

    log_message("Data samenvoegen en opslaan...", "INFO")
    df_final = df.merge(unique_stations[['FID', 'Altitude', 'Zipcode']], on='FID', how='left')
    
    df_final.to_csv(FILE_O_CSV_WEERDATA, index=False)
    
    log_message(f"Bestand opgeslagen in: {FILE_O_CSV_WEERDATA}", "SUCCES")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        usage=f"python meteo.py {Color.RESET}[{Color.CYAN}Options{Color.RESET}]",
        description=f"{Color.BLUE}Weerdata Scraper{Color.RESET}: Haalt weerdata op en slaat op in CSV formaat.",
    )
    
    parser.add_argument("-q", "--quiet", action="store_true", help="onderdruk alle terminal output.")

    args = parser.parse_args()

    if args.quiet:
        sys.stdout = open(os.devnull, 'w')

    print_banner()
    scrape_and_enrich_meteo()