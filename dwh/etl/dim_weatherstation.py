import pandas as pd
from db_config import get_engine
from rdflib import Graph
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter
from time import sleep

engine = get_engine()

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


def weatherstation(station_path):
    station=haal_stations(station_path)
    stations_met_zipcode=voeg_locatie_toe_aan_nieuwe_stations(station)
    oude_stations=stations_in_db(engine)

    # controleer op dubbels
    nieuwe_stations=stations_met_zipcode
    for i ,row in stations_met_zipcode.iterrows():
        if (oude_stations['WeatherStationID'] == row['WeatherStationID']).any():
            nieuwe_stations=nieuwe_stations.drop(index=i,axis=0)
    voeg_toe_aan_databank(engine,nieuwe_stations)
