import pandas as pd
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter
from time import sleep
from util import log_message

def haal_stations(path):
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

def voeg_locatie_toe_aan_nieuwe_stations(nieuwe_stations):
    provincies = pd.read_excel('../../data/zipcodes_num_nl_2025.xls')
    locaties = pd.read_csv('../../data/DimLocation.csv')

    for i, row in nieuwe_stations.iterrows():
        # Zoek alle matches voor de huidige stationnaam
        matches = locaties[locaties['MainMunicipality'].str.lower() == row['Name'].lower()]

        if not matches.empty:
            # Als er matches zijn, pak de eerste LocationKey
            zip_code = matches.iloc[0]['LocationKey']
            nieuwe_stations.at[i, 'Zipcode'] = zip_code
        else:
            # API niet overbelasten
            sleep(1)

            # zoek via nominatiem
            geolocator = Nominatim(user_agent="provincies_dep")
            geocode = RateLimiter(geolocator.reverse, min_delay_seconds=1)  # Max 1 verzoek per seconde
            long,lat=row[['Latitude', 'Longitude']]
            locatie=geolocator.reverse((long,lat),language='nl', timeout=1)


            postcode=locatie.raw['address'].get('postcode')
            matches = locaties[locaties['Zipcode']== 9000]
            if not matches.empty !=0:
                zip_code = matches.iloc[0]['LocationKey']
            else:
                zip_code = None

            nieuwe_stations.at[i, 'Zipcode'] = zip_code


    nieuwe_stations['LocationKey'] = nieuwe_stations['Zipcode'].astype(int)
    return nieuwe_stations

def stations_in_db(engine):
    query = "SELECT WeatherStationID FROM DimWeatherStation"
    df = pd.read_sql(query, engine)
    return df



def voeg_toe_aan_databank(engine,df):
    # Selecteer alleen de kolommen die in SQL tabel bestaan
    df = df[["WeatherStationID", "Name", "Point", "Latitude", "Longitude", "Altitude", "LocationKey"]]

    # Insert in SQL Server
    df.to_sql(
        name="DimWeatherStation",
        con=engine,
        if_exists="append",
        index=False
    )


def load_dim_weatherstation(station_path, engine):
    station=haal_stations(station_path)
    stations_met_zipcode=voeg_locatie_toe_aan_nieuwe_stations(station)
    oude_stations=stations_in_db(engine)

    # controleer op dubbels
    nieuwe_stations=stations_met_zipcode
    for i ,row in stations_met_zipcode.iterrows():
        if (oude_stations['WeatherStationID'] == row['WeatherStationID']).any():
            nieuwe_stations=nieuwe_stations.drop(index=i,axis=0)
    voeg_toe_aan_databank(engine,nieuwe_stations)

# Bijgevoegd voor in 1 script te zijn. Mijn vscode outliner is al te cluttered
def load_fact_meteo(csv_path: str, engine):
    """Laadt de wekelijkse weerdata uit weerdata.csv in FactMeteo (Volledig in Pandas, 0% SQL)"""
    log_message("Wekelijkse weerdata inlezen...", "INFO")
    
    df = pd.read_csv(csv_path)
    
    df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
    df = df.dropna(subset=['timestamp'])
    df['DateKey'] = df['timestamp'].dt.strftime('%Y%m%d').astype(int)
    
    df['MatchCode'] = df['code'].astype(str).str.extract(r'(\d+)')[0]
    
    log_message("Sleutels ophalen uit DimWeatherStation...", "INFO", tabs=1)
    try:
        df_stations = pd.read_sql_table('DimWeatherStation', engine, columns=['WeatherStationKey', 'WeatherStationID'])
    except ValueError:
        log_message("Tabel DimWeatherStation niet gevonden in de database!", "FOUT", tabs=1)
        return

    df_stations['MatchCode'] = df_stations['WeatherStationID'].astype(str).str.extract(r'(\d+)')[0]
    
    df = df.merge(df_stations, on='MatchCode', how='inner')
    
    if len(df) == 0:
        log_message("Merge mislukt! 0 rijen over. Komen de codes uit de CSV overeen met DimWeatherStation?", "FOUT", tabs=1)
        return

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

    log_message("Controleren op bestaande data in de DWH...", "INFO", tabs=1)
    try:
        df_existing = pd.read_sql_table('FactMeteo', engine, columns=['DateKey', 'WeatherStationKey'])
        
        df_merged = df.merge(df_existing, on=['DateKey', 'WeatherStationKey'], how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
        
    except ValueError:
        df_new = df

    if len(df_new) == 0:
        log_message("Geen nieuwe metingen gevonden (alles zit al in FactMeteo).", "WAARSCHUWING", tabs=1)
        return

    log_message(f"{len(df_new)} nieuwe records wegschrijven naar FactMeteo...", "INFO", tabs=1)
    
    df_new.to_sql('FactMeteo', engine, if_exists='append', index=False)
        
    log_message("FactMeteo geüpdatet", "SUCCES", tabs=1)