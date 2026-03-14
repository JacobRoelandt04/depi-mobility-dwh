import pyodbc
import numpy as np
import pandas as pd
from rdflib import Graph
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter

from dotenv import load_dotenv
import os

def verbind_met_databank():
    load_dotenv()

    db_config = {
        'server': os.getenv('DB_HOST', 'localhost'),
        'port': int(os.getenv('DB_PORT', 1433)),
        'user': os.getenv('DB_USER'),
        'password': os.getenv('DB_PASSWORD'),
        'database': os.getenv('DB_NAME'),
        'driver': '{ODBC Driver 17 for SQL Server}'  # Standaard driver voor pyodbc
    }

    try:
        connection_string = (
            f"DRIVER={db_config['driver']};"
            f"SERVER={db_config['server']},{db_config['port']};"
            f"DATABASE={db_config['database']};"
            f"UID={db_config['user']};"
            f"PWD={db_config['password']};"
        )

        # Verbinding maken met SQL Server
        db = pyodbc.connect(connection_string)
        return db.cursor()

    except pyodbc.Error as e:
        return f'Error connecting to the SQL Server database: {e}'
    except Exception as e:
        return f'Unexpected error: {e}'

def haal_weerdata_van_db(cursor):
    cursor.execute('select * from FactMeteo;')
    # temp data van csv
    #return pd.read_csv('all.csv')

def haal_stationsdata_van_db(cursor):
    cursor.execute('select * from DimWeatherStation;')
    # temp data van csv
    #return pd.read_csv('./aws_station.csv')

def voeg_provincie_toe_aan_nieuwe_stations(nieuwe_stations):
    #geef station provincie
    provincies=geef_provincie_data()

    provincies_df=[]
    for i,row in nieuwe_stations.iterrows():
        plaatsnamen=provincies.Plaatsnaam.to_numpy()

        veranderd=False
        for j in range(len(plaatsnamen)):
            if row['name'].lower()==plaatsnamen[j].lower():
                provincies_df.append(provincies.Provincie[j].capitalize())
                veranderd=True
        if veranderd==False:
            provincies_df.append(None)
    nieuwe_stations['provincie']=provincies_df

    # voeg provincie toe aant nieuwe stations, mbv nominatiem
    geolocator = Nominatim(user_agent="provincies_dep")
    for i,row in nieuwe_stations[nieuwe_stations['provincie'].isna()].iterrows():
        cor_string=row['the_geom']

        getallen= cor_string.replace("POINT (", "").replace(")", "")
        long,lat=map(float, getallen.split())

        locatie=geolocator.reverse((long,lat),language='nl')
        provincie=locatie.raw['address'].get('state')
        if provincie==None:
            provincie=locatie.raw['address'].get('county')
        nieuwe_stations.loc[i,'provincie']=provincie
    return nieuwe_stations

def voeg_nieuwe_stations_toe(lijst_stations):
    pass

def voeg_weerdata_toe_aan_db(cursor,df):
    df = df.replace({np.nan: None})

    for i,row in df.iterrows():
        timestamp_str = df['timestamp'].iloc[0]
        date_key = int(timestamp_str.split("T")[0].replace("-", ""))

        query = """
INSERT INTO FactMeteo (
    FID, DateKey, WeatherStationKey, PrecipQuantity, TempAVG, TempMax, TempMin,
    TempGrassPt100AVG, TempSoilAVG, TempSoilAVG5cm, TempSoilAVG10cm, TempSoilAVG20cm,
    TempSoilAVG50cm, WindSpeed10m, WindSpeed30m, WindGustsSpeed,
    HumidityRelShelterAvg, Pressure, SunDuration, ShortWaveFromSkyAVG, SunIntAVG
)
SELECT
    %s AS FID,
    %s AS DateKey,
    (SELECT WeatherStationKey FROM DimWeatherStation WHERE WeatherStationID = %s) AS WeatherStationKey,
    %s AS PrecipQuantity, %s AS TempAVG, %s AS TempMax, %s AS TempMin,
    %s AS TempGrassPt100AVG, %s AS TempSoilAVG, %s AS TempSoilAVG5cm,
    %s AS TempSoilAVG10cm, %s AS TempSoilAVG20cm, %s AS TempSoilAVG50cm,
    %s AS WindSpeed10m, %s AS WindSpeed30m, %s AS WindGustsSpeed,
    %s AS HumidityRelShelterAvg, %s AS Pressure, %s AS SunDuration,
    %s AS ShortWaveFromSkyAVG, %s AS SunIntAVG;
        """

        params = (
            row['FID'],
            date_key, row['code'],
            row['precip_quantity'], row['temp_avg'], row['temp_max'], row['temp_min'],
            row['temp_grass_pt100_avg'], row['temp_soil_avg'], row['temp_soil_avg_5cm'],
            row['temp_soil_avg_10cm'], row['temp_soil_avg_20cm'], row['temp_soil_avg_50cm'],
            row['wind_speed_10m'], row['wind_speed_avg_30m'], row['wind_gusts_speed'],
            row['humidity_rel_shelter_avg'], row['pressure'], row['sun_duration'],
            row['short_wave_from_sky_avg'], row['sun_int_avg']
        )
        cursor.execute(query, params)
    cursor.connection.commit()

def geef_provincie_data():
    provincies=pd.read_excel('zipcodes_num_nl_2025.xls')
    return provincies




if __name__ == "__main__":
    # verbindt  met db
    cursor=verbind_met_databank()

    #haal data op
    haal_weerdata_van_db(cursor)
    oude_data = pd.DataFrame(cursor.fetchall())
    haal_stationsdata_van_db(cursor)
    station =  cursor.fetchall()
    nieuwe_data = pd.read_csv('weerdata.csv')

    station=pd.DataFrame(station)

    #zoek naar nieuwe stations
    bestaande_stations=set(station[1])
    nieuwe_stations = nieuwe_data[~nieuwe_data['the_geom'].isin(bestaande_stations)]['the_geom'].unique()



    '''
    # ### temp ###
    nieuwe_stations=station
    # ############

    # voeg provincie toe aan nieuwe stations, mbv het excelbestand
    if(len(nieuwe_stations)>0):
        nieuwe_stations=voeg_provincie_toe_aan_nieuwe_stations(nieuwe_stations)

        print(nieuwe_stations)
        voeg_nieuwe_stations_toe(nieuwe_stations)
    '''

    #verwijder dubbele data
    data_zonder_dubbels = nieuwe_data[~nieuwe_data.set_index('FID').index.isin(oude_data.set_index(1).index)]

    voeg_weerdata_toe_aan_db(cursor,data_zonder_dubbels)
