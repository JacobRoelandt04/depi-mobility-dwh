import numpy as np
import pandas as pd

def haal_weerdata_van_db():
    # temp data van csv
    return pd.read_csv('all.csv')

def haal_stationsdata_van_db():
    # temp data van csv
    return pd.read_csv('./aws_station.csv')

def voeg_nieuwe_stations_toe(lijst_stations):
    pass

def voeg_weerdata_toe_aan_db(df):
    pass

if __name__ == "__main__":
    oude_data = haal_weerdata_van_db()
    station = haal_stationsdata_van_db()
    nieuwe_data = pd.read_csv('weerdata.csv')

    bestaande_stations=set(station['the_geom'])
    nieuwe_stations = nieuwe_data[~nieuwe_data['the_geom'].isin(bestaande_stations)]['the_geom'].unique()

    if(len(nieuwe_stations)>0):
        voeg_nieuwe_stations_toe(nieuwe_stations)

    id_oude_data = set(oude_data['FID'])
    data_zonder_dubbels = nieuwe_data[~nieuwe_data['FID'].isin(id_oude_data)]

    voeg_nieuwe_stations_toe(data_zonder_dubbels)
