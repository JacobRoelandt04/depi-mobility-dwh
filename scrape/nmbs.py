import requests
import csv
import os
import argparse
import sys
import math
import time
import re
import json
from pyprojroot import here
from datetime import datetime
from collections import defaultdict
from geopy.geocoders import Nominatim
from util import log_message, print_banner, print_seperator, Color

URL_I_JSON_IRAIL_STATIONS =     "https://api.irail.be/stations/?format=json"
URL_I_JSON_IRAIL_LIVEBOARD =    "https://api.irail.be/liveboard/"

ROOT_DIR = here()
FILE_I_CSV_DIM_LOCATION =           ROOT_DIR / "data" / "DimLocation.csv"
FILE_I_CSV_DIM_BLUEBIKE_STATION =   ROOT_DIR / "data" / "bluebike"/ "DimBlueBikeStation.csv"
FILE_O_CSV_FACT_NMBS_ARRIVALS =     ROOT_DIR / "data" / "nmbs" / "FactNMBSArrivals.csv"
FILE_IO_CSV_DIM_NMBS_STATION =      ROOT_DIR / "data" / "nmbs" / "DimNMBSStation.csv"
FILE_IO_JSON_TRAIN_CACHE =          ROOT_DIR / "data" / "nmbs" / "TrainCache.json"

SEARCH_RADIUS_M = 500

MATCH_EXCEPTIONS = {'st', 'ste', 'sint', 'saint', 'op', 'den', 'der', 'de', 'van', 'le', 'la', 'les', 'sur'}
MATCH_ALIASSES   = {'antwerp': 'antwerpen', 'brussels': 'brussel', 'bruxelles': 'brussel', 'ghent': 'gent', 'bruges': 'brugge', 'ostend': 'oostende', 'louvain': 'leuven', 'mechlin': 'mechelen',   'namur': 'namen', 'mons': 'bergen', 'tournai': 'doornik', 'liege': 'liège', 'luik': 'liège', 'airport': 'luchthaven', 'midi': 'zuid', 'central': 'centraal', 'north': 'noord', 'south': 'zuid'}

# "BE.NMBS" prefix weghalen, key is nog altijd uniek binnen België
def clean_nmbs_key(station_id):
    match = re.search(r'(?:BE\.NMBS\.|NMBS/)(\d+)', station_id)
    if match:
        return match.group(1)
    return re.sub(r'\D', '', station_id)

# Haversine formule (afstand tussen 2 punten op rond object)
def calculate_distance(lat1, lon1, lat2, lon2):
    radius_earth = 6371000 
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi/2.0)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda/2.0)**2
    return radius_earth * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))

def clean_and_split(name):
    """
    Maakt de string schoon, vertaalt bekende steden obv van opgegeven aliassen, en splitst op in unieke tokens.
    Functie gebruikt door complexe matching-engine: match_station_location().
    """
    if not name: return set(), ""
    clean_name = re.sub(r'[^\w\s]', ' ', str(name).lower())
    words = clean_name.split()
    
    processed_words = []
    for w in words:
        w_trans = MATCH_ALIASSES.get(w, w)
        if w_trans not in MATCH_EXCEPTIONS:
            processed_words.append(w_trans)
            
    return set(processed_words), " ".join(processed_words)

def calculate_match_score(stat_parts, stat_clean, mun, main_mun):
    """Berekent een betrouwbaarheidsscore tussen een stationsnaam en een DimLocation rij (MainMunicipality of Municipality)."""
    mun_parts, mun_clean = clean_and_split(mun)
    main_mun_parts, main_clean = clean_and_split(main_mun)

    score = 0
    mun_intersect = stat_parts.intersection(mun_parts)
    main_intersect = stat_parts.intersection(main_mun_parts)

    score += len(mun_intersect) * 10
    score += len(main_intersect) * 5

    if mun_intersect and len(mun_intersect) == len(mun_parts):
        score += 30
    if main_intersect and len(main_intersect) == len(main_mun_parts):
        score += 20

    if stat_clean and stat_clean == mun_clean: score += 100
    if stat_clean and stat_clean == main_clean: score += 80

    if mun_intersect and main_intersect and mun_clean != main_clean:
        score += 40

    return score

def load_dim_location(csv_path):
    """Leest DimLocation.csv in geheugen (in lijst)."""
    dim_cache = []
    
    if not os.path.exists(csv_path):
        log_message(f"DimLocation.csv niet gevonden op pad: {csv_path}", "FOUT")
        return dim_cache
        
    try:
        with open(csv_path, mode='r', encoding='utf-8-sig') as f:
            reader = csv.reader(f)
            headers = [h.strip() for h in next(reader)]
            for row in reader:
                dim_cache.append(dict(zip(headers, [v.strip() for v in row])))
                
        log_message("DimLocation.csv ingeladen.", "SUCCES")
    except Exception as e:
        log_message(f"DimLocation.csv inladen mislukt: {e}", "FOUT")
        
    return dim_cache

def load_bluebike_stations(csv_path):
    """
    Leest DimBlueBikeStation.csv in geheugen (in lijst).
    BlueBike stations (id, lat, lon) nodig voor filteren treinstations.
    """
    bike_stations = []
    
    if not os.path.exists(csv_path):
        log_message(f"DimBlueBikeStation.csv niet gevonden op pad: {csv_path}", "FOUT")
        return bike_stations

    try:
        with open(csv_path, mode='r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                station_key = str(row['BlueBikeStationKey']).strip()
                bike_stations.append({
                    'id': station_key, 
                    'lat': float(row['Latitude']), 
                    'lon': float(row['Longitude'])
                })
                
        log_message("DimBlueBikeStation.csv ingeladen.", "SUCCES")
    except Exception as e:
        log_message(f"DimBlueBikeStation.csv inladen mislukt: {e}", "FOUT")
        
    return bike_stations

def load_nmbs_cache(csv_path):
    """
    Leest DimNMBSStation in geheugen.
    Nodig om te voorkomen dat we bij elke run van het script onnodig de locatie van elk station moeten herberekenen, aangezien deze zelden veranderen.
    """
    cache = {}
    if os.path.exists(csv_path):
        try:
            with open(csv_path, mode='r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    cache[row['NMBSStationKey']] = row['LocationKey']
            log_message("DimNMBSStation.csv ingeladen.", "SUCCES")
        except Exception as e:
            log_message(f"DimNMBSStation.csv inladen mislukt: {e}", "FOUT")
    return cache

def load_processed_trains(filepath, current_time):
    """
    Leest de recent verwerkte treinen in en verwijdert data ouder dan 3 uur.
    Anders groeit cache file oneindig lang 
    """
    processed = {}
    if os.path.exists(filepath):
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                oud_geheugen = json.load(f)
                processed = {k: v for k, v in oud_geheugen.items() if current_time - v < 10800}
            log_message("TrainCache.json ingeladen.", "SUCCES")
        except Exception as e:
            log_message(f"TrainCache.json inladen mislukt: {e}", "FOUT")
    return processed

def fetch_train_stations():
    """Alle NMBS stations ophalen."""
    try:
        response = requests.get(URL_I_JSON_IRAIL_STATIONS, timeout=10)
        response.raise_for_status()
        log_message("Alle NMBS-stations opgehaald.", "SUCCES")
        return response.json().get('station', [])
    except Exception as e:
        log_message(f"Kan NMBS stations niet ophalen: {e}", "FOUT")
        return []

def filter_stations_by_radius(train_stations, bike_stations, radius):
    """Enkel NMBS stations behouden die een BlueBike station hebben binnen de opgegeven straal."""
    filtered = []
    for ts in train_stations:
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
                'bluebike_ids': nearby_bikes
            })
    return filtered
    
def fetch_arrivals(station_id, current_time, end_timestamp, processed_trains_dict):
    """
    Voor een gegeven station, alle aankomsten ophalen binnen het tijdsvenster (standaard: 1 uur).
    Kans op dubbele treinen is onmogelijk door gecachte treinen te vergelijken met die dat nu worden binnengehaald. Unieke ID per trein wordt gekoppeld aan huidige tijd (aanroep script)
    zo kan er onderscheid worden gemaakt tussen al verwerkte treinen en nieuwe treinen.
    """
    valid_arrivals = []
    try:
        response = requests.get(URL_I_JSON_IRAIL_LIVEBOARD, params={'id': station_id, 'arrdep': 'arrival', 'format': 'json'}, timeout=10)
        response.raise_for_status()
        
        for arr in response.json().get('arrivals', {}).get('arrival', []):
            vehicle = arr.get('vehicle', 'onbekend')
            planned_time = int(arr.get('time', 0))
            actual_time = planned_time + int(arr.get('delay', 0))
            
            # trein binnen window?
            if current_time <= actual_time <= end_timestamp:
                unique_train_id = f"{station_id}_{vehicle}_{planned_time}"
                
                # trein al verwerkt in vorige runs?
                if unique_train_id not in processed_trains_dict:
                    processed_trains_dict[unique_train_id] = current_time
                    valid_arrivals.append(actual_time)
                    
        return valid_arrivals
    except Exception:
        return []

def match_station_location(station_name, lat, lon, dim_cache, current_idx=0, total_idx=0):
    """
    Complexe matching-engine om de juiste LocationKey te vinden voor een NMBS station, op basis van naam en als fallback geolocatie.
    Geolocatie dient als fallback omdat dit traag is en onze server kan IP-bannen als we te vaak requests sturen:
        Per request minimum 1 seconde (hier 2 voor zekerheid) wachten voor een totaal aan 125 stations is gewoon te veel.     
    """
    stat_parts, stat_clean = clean_and_split(station_name)

    def trigger_fallback(reason):
        sys.stdout.write('\r' + ' ' * 100 + '\r')
        sys.stdout.flush()
        
        log_message(f"Fallback voor: {station_name} - {reason}", "WAARSCHUWING")
        
        if total_idx > 0:
            log_message("Voortgang...", "VOORTGANG", current=current_idx, max=total_idx)
        
        try:
            time.sleep(2) 
            geolocator = Nominatim(user_agent="depi_nmbs_scraper_g07")
            location = geolocator.reverse(f"{lat}, {lon}", exactly_one=True, timeout=10)
            
            if location and 'address' in location.raw:
                postcode = location.raw['address'].get('postcode')
                if postcode:
                    pc_candidates = [r for r in dim_cache if str(r.get('Zipcode', '')).strip() == str(postcode).strip()]
                    
                    if not pc_candidates: return None
                    if len(pc_candidates) == 1: return pc_candidates[0]['LocationKey']
                    
                    best_pc_score = -1
                    best_pc_key = pc_candidates[0]['LocationKey'] 
                    for row in pc_candidates:
                        score = calculate_match_score(stat_parts, stat_clean, row.get('Municipality', ''), row.get('MainMunicipality', ''))
                        if score > best_pc_score:
                            best_pc_score = score
                            best_pc_key = row['LocationKey']
                            
                    return best_pc_key
        except Exception:
            pass 
        return None

    candidates = []
    for row in dim_cache:
        score = calculate_match_score(stat_parts, stat_clean, row.get('Municipality', ''), row.get('MainMunicipality', ''))
        if score > 0:
            candidates.append({'key': row['LocationKey'], 'score': score, 'row': row})

    if not candidates:
        return trigger_fallback("0 overlappende woorden gevonden")

    max_score = max(c['score'] for c in candidates)
    best_candidates = [c for c in candidates if c['score'] == max_score]

    if len(best_candidates) == 1:
        return best_candidates[0]['key']

    tie_breakers = [c for c in best_candidates if c['row'].get('Municipality', '').strip().lower() == c['row'].get('MainMunicipality', '').strip().lower()]
    if len(tie_breakers) == 1:
        return tie_breakers[0]['key']

    return trigger_fallback(f"Ex aequo voor hoogste score ({max_score}) over {len(best_candidates)} mogelijke locaties")

def export_dim_nmbs(stations):
    """
    Dubbels vermeden door mode='w' (overschrijft altijd bestand).
    Wordt enkel overschreven als er nieuwe geldige stations zijn gevonden (Dus nooit...). 
    """
    os.makedirs(os.path.dirname(FILE_IO_CSV_DIM_NMBS_STATION), exist_ok=True)
    with open(FILE_IO_CSV_DIM_NMBS_STATION, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['NMBSStationKey', 'StationName', 'Latitude', 'Longitude','LocationKey'])
        for st in stations:
            nmbs_key = clean_nmbs_key(st['id'])
            writer.writerow([nmbs_key, st['name'], st['lat'], st['lon'], st.get('location_key', '')])

def export_fact_nmbs_arrivals(data):
    """
    Nieuwe data wordt altijd toegevoegd (want feitentabel).
    Dubbele treinen al gefilterd in fetch_arrivals().
    """
    file_exists = os.path.isfile(FILE_O_CSV_FACT_NMBS_ARRIVALS)
    os.makedirs(os.path.dirname(FILE_O_CSV_FACT_NMBS_ARRIVALS), exist_ok=True)
    
    with open(FILE_O_CSV_FACT_NMBS_ARRIVALS, mode='a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(['NMBSStationKey', 'DateKey', 'TimeKey', 'BlueBikeStationKey', 'ArrivalCount'])
        for row in data:
            nmbs_key = clean_nmbs_key(row['station_id'])
            bb_key = re.sub(r'\D', '', str(row['bluebike_id']))
            writer.writerow([nmbs_key, row['date'], row['time'], bb_key, row['count']])

def export_processed_trains(filepath, processed_dict):
    """
    Cache van recente treinen (3uur) wordt aangevuld in JSON
    JSON omdat datatypes behouden worden en de key-value structuur toepasselijk is hiervoor.
    """
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(processed_dict, f)

if __name__ == "__main__":
    script_start_time = time.time()

    parser = argparse.ArgumentParser(
        usage=f"python nmbs.py {Color.RESET}[{Color.CYAN}Options{Color.RESET}]",
        description=f"{Color.BLUE}Train Arrival Scraper{Color.RESET}: Haalt trein aankomsten op en slaat op in CSV formaat.",
    )
    
    parser.add_argument("-q", "--quiet", action="store_true", help="onderdruk alle terminal output.")
    parser.add_argument("-w", "--window", type=int, default=3600, help="zoekvenster in de toekomst, in sec (default: 3600).")

    args = parser.parse_args()

    log_dir = ROOT_DIR / "logs" / "nmbs"
    log_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%d-%m-%Y_%H-%M")
    log_file_path = log_dir / f"nmbs_{timestamp}.log"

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

    log_files = sorted(log_dir.glob("nmbs_*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old_log in log_files[5:]:
        try:
            old_log.unlink()
        except OSError:
            pass

    print_banner("NMBS")

    print_seperator("=", 70, title="VOORBEREIDING")

    log_message("Dimensiedata inladen...", "INFO")
    dim_location_cache = load_dim_location(FILE_I_CSV_DIM_LOCATION)
    bike_stations = load_bluebike_stations(FILE_I_CSV_DIM_BLUEBIKE_STATION)
    nmbs_station_cache = load_nmbs_cache(FILE_IO_CSV_DIM_NMBS_STATION)
    log_message(f"Aantal locaties", "RESULTAAT", result=len(dim_location_cache))
    log_message(f"Aantal Blue-Bike-stations", "RESULTAAT", result=len(bike_stations))
    log_message(f"Aantal NMBS-stations uit cache", "RESULTAAT", result=len(nmbs_station_cache) ,newline_append=1)

    log_message(f"Treinstations filteren (op straal van {SEARCH_RADIUS_M}m)...", "INFO")
    train_stations = fetch_train_stations()
    if not train_stations:
        log_message("Geen NMBS-stations opgehaald (mogelijk DNS/netwerkprobleem). Script afgebroken.", "FOUT")
        print_seperator("=", 70)
        sys.exit(1)
    filtered_stations = filter_stations_by_radius(train_stations, bike_stations, SEARCH_RADIUS_M)
    log_message(f"Aantal NMBS-stations", "RESULTAAT", result=len(train_stations))
    log_message("Aantal geldige NMBS-stations", "RESULTAAT", result=len(filtered_stations), newline_append=1)

    current_station_keys = {clean_nmbs_key(s['id']) for s in filtered_stations}
    filtered_are_unknown = current_station_keys.issubset(set(nmbs_station_cache.keys()))
    
    log_message("Stations in cache controleren...", "INFO")
    if filtered_are_unknown and nmbs_station_cache:
        log_message("Alle stations gekend in cache: adresberekening overslaan.", "SUCCES", newline_append=1)
        needs_recalculating = False
    else:
        log_message("Nieuwe/ontbrekende stations: alle locaties herberekenen...", "WAARSCHUWING", newline_append=1)
        needs_recalculating = True

    current_time = script_start_time
    
    log_message("Aankomsten cache inladen...", "INFO")
    processed_trains_dict = load_processed_trains(FILE_IO_JSON_TRAIN_CACHE, current_time)
    log_message("Aantal recente treinen in cache", "RESULTAAT", result=len(processed_trains_dict))

    try:
        end_time = current_time + args.window
        start_str = datetime.fromtimestamp(current_time).strftime('%H:%M:%S')
        end_str = datetime.fromtimestamp(end_time).strftime('%H:%M:%S')
        
        print_seperator("-", 70, title="ZOEKEN", newline_prepend=1)
        log_message(f"Aankomsten zoeken tussen {start_str} en {end_str}...", "TIJD")
        
        new_grouping = defaultdict(int)
        new_train_count = 0
        unique_stations_to_write = {}
        
        for index, station in enumerate(filtered_stations, 1):
            log_message("Voortgang...", "VOORTGANG", current=index, max=len(filtered_stations))

            if station['id'] not in unique_stations_to_write:
                station_key_clean = clean_nmbs_key(station['id'])
                
                if needs_recalculating:
                    station['location_key'] = match_station_location(
                        station['name'], 
                        station['lat'], 
                        station['lon'], 
                        dim_location_cache, 
                        current_idx=index, 
                        total_idx=len(filtered_stations)
                    )
                else:
                    station['location_key'] = nmbs_station_cache.get(station_key_clean, '')
                    
                unique_stations_to_write[station['id']] = station

            arrival_times = fetch_arrivals(station['id'], current_time, end_time, processed_trains_dict)
            
            for timestamp in arrival_times:
                dt = datetime.fromtimestamp(timestamp)
                for bb_id in station['bluebike_ids']:
                    key = (dt.strftime("%Y%m%d"), dt.strftime("%H%M%S"), station['id'], station['name'], bb_id)
                    new_grouping[key] += 1
                new_train_count += 1

        print_seperator("-", 70, newline_append=1)
        log_message("Data ophalen en verwerken voltooid.", "INFO")
        log_message("Aantal nieuwe treinen verwerkt", "RESULTAAT", result=new_train_count)

        processed_data = [{'date': d, 'time': t, 'station_id': sid, 'station_name': st, 'bluebike_id': bb_id, 'count': c} 
                            for (d, t, sid, st, bb_id), c in new_grouping.items()]

        if needs_recalculating:
            export_dim_nmbs(list(unique_stations_to_write.values()))
            log_message("DimNMBSStation.csv geüpdatet.", "SUCCES")
            
        if processed_data:
            export_fact_nmbs_arrivals(processed_data)
            log_message("Nieuwe aankomsten weggeschreven naar FactNMBSArrivals.csv.", "SUCCES")
        else:
            log_message("Geen nieuwe treinen binnen tijdsvenster.", "INFO")

        export_processed_trains(FILE_IO_JSON_TRAIN_CACHE, processed_trains_dict)

        print_seperator("=", 70)

    except KeyboardInterrupt:
        log_message("Script gestopt door gebruiker", "INFO")