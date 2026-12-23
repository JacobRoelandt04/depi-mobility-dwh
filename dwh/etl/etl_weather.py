import os
import pandas as pd
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter
from time import sleep
from util import log_message
import logging

# Dempt
logging.getLogger('geopy').setLevel(logging.ERROR)

def haal_stations(path):
    log_message(f"{path.name}...", "LADEN", tabs=1)
    df = pd.read_csv(path)

    # Hernoem kolommen
    df = df.rename(columns={
        "FID": "WeatherStationID",
        "name": "Name",
        "the_geom": "Point",
        "altitude": "Altitude"
    })

    # Split POINT(x y) in Latitude en Longitude
    df["Latitude"] = df["Point"].str.extract(r'POINT \(([\d\.-]+)')[0].astype(float)
    df["Longitude"] = df["Point"].str.extract(r'POINT \([\d\.-]+ ([\d\.-]+)\)')[0].astype(float)

    return df

def voeg_locatie_toe_aan_nieuwe_stations(nieuwe_stations, locaties_dir, engine):
    locaties = pd.read_csv(locaties_dir, dtype={'Zipcode': str})

    nieuwe_stations['LocationKey'] = -1 
    
    nieuwe_inferred_locaties = []
    # Nominatim raadt een contactadres in de user agent aan: instelbaar via .env
    geolocator = Nominatim(user_agent=os.getenv("NOMINATIM_USER_AGENT", "depi-student-project"))
    
    reverse_geocode = RateLimiter(geolocator.reverse, min_delay_seconds=1)

    for i, row in nieuwe_stations.iterrows():
        municipality_name = str(row['Name']).strip()
        matches = locaties[locaties['MainMunicipality'].str.lower() == municipality_name.lower()]

        if not matches.empty:
            nieuwe_stations.at[i, 'LocationKey'] = matches.iloc[0]['LocationKey']
        else:
            lat, long = row['Latitude'], row['Longitude']
            
            try:
                locatie = reverse_geocode((lat, long), language='nl', timeout=5)
                
                if locatie and 'address' in locatie.raw:
                    address = locatie.raw['address']
                    postcode = str(address.get('postcode', ''))
                    
                    if not postcode:
                        continue
                        
                    matches = locaties[locaties['Zipcode'] == postcode]
                    
                    if not matches.empty:
                        nieuwe_stations.at[i, 'LocationKey'] = matches.iloc[0]['LocationKey']
                    else:
                        new_location_key = int(locaties['LocationKey'].max()) + 1
                        
                        new_municipality = address.get('city', address.get('town', address.get('village', municipality_name)))
                        new_province = address.get('state', 'ONBEKEND')
                        
                        new_loc_row = {
                            'LocationKey': new_location_key,
                            'Zipcode': postcode,
                            'Province': new_province.upper(),
                            'MainMunicipality': new_municipality.upper(),
                            'Municipality': new_municipality
                        }
                        
                        locaties = pd.concat([locaties, pd.DataFrame([new_loc_row])], ignore_index=True)
                        
                        nieuwe_inferred_locaties.append(new_loc_row)
                        
                        nieuwe_stations.at[i, 'LocationKey'] = new_location_key
                        log_message(f"Nieuwe locatie aangemaakt voor postcode {postcode} ({new_municipality})", "INFO", tabs=2)
            
            except Exception as e:
                log_message(f"Geocoding gefaald voor {row['Name']}: {e}", "FOUT", tabs=1)

    if nieuwe_inferred_locaties:
        df_new_locs = pd.DataFrame(nieuwe_inferred_locaties)
        
        log_message(f"{len(df_new_locs)} inferred locaties naar DB schrijven...", "INFO", tabs=1)
        df_new_locs.to_sql('DimLocation', engine, if_exists='append', index=False)
        
        log_message("DimLocation.csv updaten...", "INFO", tabs=1)
        df_new_locs.to_csv(locaties_dir, mode='a', header=False, index=False)

    return nieuwe_stations

def stations_in_db(engine):
    query = "SELECT WeatherStationID FROM DimWeatherStation"
    df = pd.read_sql(query, engine)
    return df

def voeg_toe_aan_databank(engine,df):
    df = df[["WeatherStationID", "Name", "Point", "Latitude", "Longitude", "Altitude", "LocationKey"]]

    df.to_sql(
        name="DimWeatherStation",
        con=engine,
        if_exists="append",
        index=False
    )

def load_dim_weatherstation(station_path, locaties_dir, engine):
    station = haal_stations(station_path)
    
    oude_stations = stations_in_db(engine)

    log_message("Controleren op nieuwe weerstations...", "INFO", tabs=1)
    
    if not oude_stations.empty:
        nieuwe_stations = station[~station['WeatherStationID'].isin(oude_stations['WeatherStationID'])].copy()
    else:
        nieuwe_stations = station.copy()

    if nieuwe_stations.empty:
        log_message("Geen nieuwe stations gevonden. Geocoding wordt overgeslagen.", "INFO", tabs=1)
        return # Script stopt hier voor de Dimensie, bespaart enorm veel tijd!

    log_message("Nieuwe entries gevonden, geocoding starten...", "RESULTAAT", result=len(nieuwe_stations), tabs=1)
    stations_met_zipcode = voeg_locatie_toe_aan_nieuwe_stations(nieuwe_stations, locaties_dir, engine)
    
    log_message("Schrijven naar DimWeatherStation...", "INFO", tabs=1)
    voeg_toe_aan_databank(engine, stations_met_zipcode)
    log_message("DimWeatherStation geupdatet", "SUCCES", tabs=1)

#fact
def load_fact_meteo(csv_path: str, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df = pd.read_csv(csv_path)
    
    df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
    df = df.dropna(subset=['timestamp'])
    df['DateKey'] = df['timestamp'].dt.strftime('%Y%m%d').astype(int)
    
    df['MatchCode'] = df['code'].astype(str).str.extract(r'(\d+)')[0]
    
    try:
        log_message("WeatherStationKeys uit DimWeatherStation halen...", "INFO", tabs=1)
        df_stations = pd.read_sql_table('DimWeatherStation', engine, columns=['WeatherStationKey', 'WeatherStationID'])
    except ValueError as e:
        log_message(f"Kon WeatherStationKeys niet uit DimWeatherStation halen: {e}", "FOUT", tabs=1)
        return

    df_stations['MatchCode'] = df_stations['WeatherStationID'].astype(str).str.extract(r'(\d+)')[0]
    
    df = df.merge(df_stations, on='MatchCode', how='inner')
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df = df.drop_duplicates(subset=['DateKey', 'WeatherStationKey'])
    
    mapping = {
        'DateKey': 'DateKey',
        'WeatherStationKey': 'WeatherStationKey',
        'precip_quantity': 'PrecipQuantity',
        'temp_avg': 'TempAVG',
        'temp_max': 'TempMax',
        'temp_min': 'TempMin',
        'temp_grass_pt100_avg': 'TempGrassPt100AVG',
        'temp_soil_avg': 'TempSoilAVG',
        'temp_soil_avg_5cm': 'TempSoilAVG5cm',
        'temp_soil_avg_10cm': 'TempSoilAVG10cm',
        'temp_soil_avg_20cm': 'TempSoilAVG20cm',
        'temp_soil_avg_50cm': 'TempSoilAVG50cm',
        'wind_speed_10m': 'WindSpeed10m',
        'wind_speed_avg_30m': 'WindSpeed30m',
        'wind_gusts_speed': 'WindGustsSpeed',
        'humidity_rel_shelter_avg': 'HumidityRelShelterAvg',
        'pressure': 'Pressure',
        'sun_duration': 'SunDuration',
        'short_wave_from_sky_avg': 'ShortWaveFromSkyAVG',
        'sun_int_avg': 'SunIntAVG'
    }
    
    df = df[list(mapping.keys())].rename(columns=mapping)

    try:
        log_message("Bestaande entries in DWH opzoeken...", "INFO", tabs=1)
        df_existing = pd.read_sql_table('FactMeteo', engine, columns=['DateKey', 'WeatherStationKey'])
        df_merged = df.merge(df_existing, on=['DateKey', 'WeatherStationKey'], how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])        
    except ValueError as e:
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        df_new = df

    if not df_new.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_new),tabs=1)
        log_message("Schrijven naar FactMeteo...", "INFO", tabs=1)
        df_new.to_sql('FactMeteo', engine, if_exists='append', index=False)
        log_message("FactMeteo geupdatet", "SUCCES", tabs=1)
    else:
        log_message("Geen nieuwe entries", "INFO", tabs=1)
        return

    
        