import ast
import glob
import json
import logging
import os
import pandas as pd
from time import sleep
from util import log_message
from db_config import get_engine
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter


def stations_in_db(engine):
    df = pd.read_sql("select * from DimCo2Stations", engine)
    return df

def haal_json_op(path_pattern: str):
    bestanden = glob.glob(path_pattern)

    if not bestanden:
        raise FileNotFoundError(f"Geen bestand gevonden voor patroon: {path_pattern}")

    dfs = []
    for bestand in bestanden:
        with open(bestand, 'r') as f:
            data = json.load(f)
        dfs.append(pd.json_normalize(data['results']))

    df = pd.concat(dfs, ignore_index=True)
    df = df.drop_duplicates(subset=['id'])

    te_houden_kolommen = ['id', 'name', 'isMobile', 'isMonitor', 'instruments', 'sensors', 'licenses', 'bounds', 'owner.id', 'owner.name', 'provider.id', 'provider.name', 'coordinates.latitude', 'coordinates.longitude']
    df = df[te_houden_kolommen]

    df = df.rename(columns={'id':'station_id','owner.id': 'owner_id','owner.name': 'owner_name','provider.id': 'provider_id','provider.name': 'provider_name','coordinates.latitude': 'latitude','coordinates.longitude': 'longitude','isMobile': 'is_mobile','isMonitor': 'is_monitor',})

    return df

def voeg_locatie_toe_aan_nieuwe_stations(nieuwe_stations, locaties_dir, engine):
    locaties = pd.read_csv(locaties_dir, dtype={'Zipcode': str})

    nieuwe_stations['LocationKey'] = -1

    nieuwe_inferred_locaties = []
    # Nominatim raadt een contactadres in de user agent aan: instelbaar via .env
    geolocator = Nominatim(user_agent=os.getenv("NOMINATIM_USER_AGENT", "depi-student-project"))

    reverse_geocode = RateLimiter(geolocator.reverse, min_delay_seconds=1)

    for i, row in nieuwe_stations.iterrows():
        municipality_name = str(row['name']).strip()
        matches = locaties[locaties['MainMunicipality'].str.lower() == municipality_name.lower()]

        if not matches.empty:
            nieuwe_stations.at[i, 'LocationKey'] = matches.iloc[0]['LocationKey']
        else:
            lat, long = row['latitude'], row['longitude']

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
                log_message(f"Geocoding gefaald voor {row['name']}: {e}", "FOUT", tabs=1)

    if nieuwe_inferred_locaties:
        df_new_locs = pd.DataFrame(nieuwe_inferred_locaties)

        log_message(f"{len(df_new_locs)} inferred locaties naar DB schrijven...", "INFO", tabs=1)
        df_new_locs.to_sql('DimLocation', engine, if_exists='append', index=False)

        log_message("DimLocation.csv updaten...", "INFO", tabs=1)
        df_new_locs.to_csv(locaties_dir, mode='a', header=False, index=False)

    return nieuwe_stations


def load_dim_co2station(station_path, locaties_dir, engine):
    station = haal_json_op(station_path)

    oude_stations = stations_in_db(engine)

    log_message("Controleren op nieuwe weerstations...", "INFO", tabs=1)

    if not oude_stations.empty:
        nieuwe_stations = station[~station['station_id'].isin(oude_stations['station_id'])].copy()
    else:
        nieuwe_stations = station.copy()

    if nieuwe_stations.empty:
        log_message("Geen nieuwe stations gevonden. Geocoding wordt overgeslagen.", "INFO", tabs=1)
        return # Script stopt hier voor de Dimensie, bespaart enorm veel tijd!

    log_message("Nieuwe entries gevonden, geocoding starten...", "RESULTAAT", result=len(nieuwe_stations), tabs=1)
    stations_met_zipcode = voeg_locatie_toe_aan_nieuwe_stations(nieuwe_stations, locaties_dir, engine)

    log_message("Schrijven naar DimCo2Station...", "INFO", tabs=1)
    voeg_toe_aan_databank(engine, stations_met_zipcode)
    log_message("DimCo2Station geupdatet", "SUCCES", tabs=1)

def voeg_toe_aan_databank(engine, df):
    df = df[[
        'station_id', 'name', 'is_mobile', 'is_monitor',
        'LocationKey', 'owner_id', 'owner_name',
        'provider_id', 'provider_name',
        'instruments', 'sensors', 'licenses'
    ]]

    for col in ['instruments', 'sensors', 'licenses']:
        df[col] = df[col].apply(lambda x: json.dumps(x) if isinstance(x, list) else x)

    df.to_sql(
        name='dimCo2Stations',
        con=engine,
        if_exists='append',
        index=False
    )

def load_fact_co2(data_path, engine):
    df = haal_co2_data_op(data_path)

    log_message("Controleren op nieuwe metingen...", "INFO", tabs=1)
    oude_metingen = pd.read_sql("SELECT period_datetime_from, sensor_id FROM FactCo2Measurements", engine)

    if not oude_metingen.empty:
        df['period.datetimeFrom.utc'] = pd.to_datetime(df['period.datetimeFrom.utc'], utc=True)
        oude_metingen['period_datetime_from'] = pd.to_datetime(oude_metingen['period_datetime_from'], utc=True)

        merge_key = df[['sensor_id', 'period.datetimeFrom.utc']].rename(columns={'period.datetimeFrom.utc': 'period_datetime_from'})
        bestaand = merge_key.merge(oude_metingen, on=['sensor_id', 'period_datetime_from'], how='inner')

        nieuwe_metingen = df[~df.index.isin(bestaand.index)].copy()

    if nieuwe_metingen.empty:
        log_message("Geen nieuwe metingen gevonden.", "INFO", tabs=1)
        return

    # Sensor -> station mapping uit DB
    stations_df = pd.read_sql("SELECT station_id, sensors FROM dimCo2Stations", engine)

    def safe_parse(x):
        if not isinstance(x, str):
            return x
        try:
            return json.loads(x)
        except json.JSONDecodeError as e:
            print(f"Parse fout: {e}\nWaarde: {x[:100]}")
            return None

    stations_df['sensors'] = stations_df['sensors'].apply(safe_parse)
    stations_exploded = stations_df.explode('sensors')
    stations_exploded['sensor_id'] = stations_exploded['sensors'].apply(
        lambda x: x['id'] if isinstance(x, dict) else None
    )
    sensor_station_map = stations_exploded[['sensor_id', 'station_id']].dropna()
    sensor_station_map['sensor_id'] = sensor_station_map['sensor_id'].astype(int)

    nieuwe_metingen = nieuwe_metingen.merge(sensor_station_map, on='sensor_id', how='left')

    log_message("Nieuwe metingen gevonden, schrijven naar DB...", "RESULTAAT", result=len(nieuwe_metingen), tabs=1)

    nieuwe_metingen = nieuwe_metingen.rename(columns={
        'period.datetimeFrom.utc': 'period_datetime_from',
        'period.datetimeTo.utc': 'period_datetime_to',
        'coverage.percentComplete': 'coverage_percent',
        'summary.min': 'summary_min',
        'summary.max': 'summary_max',
        'summary.avg': 'summary_avg',
        'summary.median': 'summary_median',
        'coverage.expectedCount': 'expected_count',
        'coverage.observedCount': 'observed_count',
        'flagInfo.hasFlags': 'has_flags',
    })

    nieuwe_metingen['period_datetime_from'] = pd.to_datetime(nieuwe_metingen['period_datetime_from'], utc=True).dt.tz_localize(None)
    nieuwe_metingen['period_datetime_to'] = pd.to_datetime(nieuwe_metingen['period_datetime_to'], utc=True).dt.tz_localize(None)

    nieuwe_metingen = nieuwe_metingen[[
        'sensor_id', 'station_id', 'value',
        'period_datetime_from', 'period_datetime_to', 'coverage_percent',
        'summary_min', 'summary_max', 'summary_avg', 'summary_median',
        'expected_count', 'observed_count', 'has_flags'
    ]]

    try:
        nieuwe_metingen.to_sql(
            name='FactCo2Measurements',
            con=engine,
            if_exists='append',
            index=False,
            chunksize=500
        )
    except Exception as e:
        print(f"Fout bij wegschrijven: {e}")
        # Schrijf de problematische rijen weg voor inspectie
        nieuwe_metingen.to_csv('/tmp/debug_metingen.csv', index=False)

    print("Rijen opgeslagen in /tmp/debug_metingen.csv voor inspectie")
    log_message("FactCo2Measurements geupdatet", "SUCCES", tabs=1)


def haal_co2_data_op(path_pattern: str):
    bestanden = glob.glob(path_pattern)
    if not bestanden:
        raise FileNotFoundError(f"Geen bestand gevonden voor patroon: {path_pattern}")

    dfs = []
    for bestand in bestanden:
        dfs.append(pd.read_csv(bestand))

    df = pd.concat(dfs, ignore_index=True)
    df = df.drop_duplicates(subset=['sensor_id', 'period.datetimeFrom.utc'])
    return df

if __name__ == '__main__':
    engine = get_engine()
    load_dim_co2station('../../data/openaq_locaties*.json', '../../data/DimLocation.csv',engine)
    load_fact_co2('../../data/openaq_data*.csv', engine)
