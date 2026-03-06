from mariadb import connect

import numpy as np
import pandas as pd
from rdflib import Graph
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter


def verbind_met_databank():
    # databank gegevens
    db_config={
        'host': 'localhost',
        'port': 3306,
        'user': 'dwh',
        'password': 'pwd',
        'database': 'DWH',
    }

    try:
        # verbind met databank
        db=connect(**db_config)
        return db.cursor()


    except Exception as e:
        return (f'Error connecting to the SQL Server database: {e}')

def haal_weerdata_van_db():
    # temp data van csv
    return pd.read_csv('all.csv')

def haal_stationsdata_van_db():
    # temp data van csv
    return pd.read_csv('./aws_station.csv')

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

def voeg_weerdata_toe_aan_db(df):
    pass

def geef_provincie_data():
    provincies=pd.read_excel('zipcodes_num_nl_2025.xls')
    return provincies




if __name__ == "__main__":
    # verbindt  met db
    cursor=verbind_met_databank()
    print(cursor)
    print(cursor.execute("select * from DimDate"))

    #haal data op
    oude_data = haal_weerdata_van_db()
    station = haal_stationsdata_van_db()
    nieuwe_data = pd.read_csv('weerdata.csv')

    #zoek naar nieuwe stations
    bestaande_stations=set(station['the_geom'])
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
    id_oude_data = set(oude_data['FID'])
    data_zonder_dubbels = nieuwe_data[~nieuwe_data['FID'].isin(id_oude_data)]

    voeg_weerdata_toe_aan_db(data_zonder_dubbels)
