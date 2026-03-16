import pandas as pd
from sqlalchemy import text

def load_dim_weatherstation(csv_path: str, engine):
    """Laadt de unieke weerstations uit de meetdata in DimWeatherStation"""
    print(f"Loading DimWeatherStation from {csv_path}...")
    
    df = pd.read_csv(csv_path)
    
    df_stations = df[['FID', 'code', 'the_geom', 'Latitude', 'Longitude', 'Altitude', 'Zipcode']].drop_duplicates(subset=['FID']).copy()
    
    df_stations = df_stations.rename(columns={
        'FID': 'WeatherStationID',
        'code': 'Name',
        'the_geom': 'Point'
    })
    
    db_locaties = pd.read_sql("SELECT LocationKey, Zipcode FROM DimLocation", engine)
    
    df_stations['Zipcode'] = df_stations['Zipcode'].astype(str).str.replace(r'\.0$', '', regex=True)
    db_locaties['Zipcode'] = db_locaties['Zipcode'].astype(str).str.strip()
    
    df_stations = df_stations.merge(db_locaties, on='Zipcode', how='left')
    
    kolommen = ['WeatherStationID', 'Name', 'Point', 'Latitude', 'Longitude', 'Altitude', 'LocationKey']
    df_stations = df_stations[kolommen]
    
    with engine.begin() as conn:
        df_stations.to_sql('Stg_DimWeatherStation', conn, if_exists='replace', index=False)
        
        sql = """
        INSERT INTO DimWeatherStation (WeatherStationID, Name, Point, Latitude, Longitude, Altitude, LocationKey)
        SELECT s.WeatherStationID, s.Name, s.Point, s.Latitude, s.Longitude, s.Altitude, s.LocationKey
        FROM Stg_DimWeatherStation s
        WHERE NOT EXISTS (
            SELECT 1 FROM DimWeatherStation d
            WHERE d.WeatherStationID = s.WeatherStationID
        );
        """
        conn.execute(text(sql))
        conn.execute(text("DROP TABLE Stg_DimWeatherStation"))
        print(f"DimWeatherStation succesvol geladen/geüpdatet met {len(df_stations)} stations!")

def load_fact_meteo(csv_path: str, engine):
    """Laadt de wekelijkse weerdata in FactMeteo"""
    print(f"Loading FactMeteo from {csv_path}...")
    
    df = pd.read_csv(csv_path)
    
    df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
    df = df.dropna(subset=['timestamp'])
    df['DateKey'] = df['timestamp'].dt.strftime('%Y%m%d').astype(int)
    
    df_stations = pd.read_sql("SELECT WeatherStationKey, WeatherStationID FROM DimWeatherStation", engine)
    
    df = df.merge(df_stations, left_on='FID', right_on='WeatherStationID', how='inner')
    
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

    with engine.begin() as conn:
        df.to_sql('Stg_FactMeteo', conn, if_exists='replace', index=False)
        
        sql = """
        INSERT INTO FactMeteo (DateKey, WeatherStationKey, PrecipQuantity, TempAVG, TempMax, TempMin, TempGrassPt100AVG, TempSoilAVG, TempSoilAVG5cm, TempSoilAVG10cm, TempSoilAVG20cm, TempSoilAVG50cm, WindSpeed10m, WindSpeed30m, WindGustsSpeed, HumidityRelShelterAvg, Pressure, SunDuration, ShortWaveFromSkyAVG, SunIntAVG)
        SELECT s.DateKey, s.WeatherStationKey, s.PrecipQuantity, s.TempAVG, s.TempMax, s.TempMin, s.TempGrassPt100AVG, s.TempSoilAVG, s.TempSoilAVG5cm, s.TempSoilAVG10cm, s.TempSoilAVG20cm, s.TempSoilAVG50cm, s.WindSpeed10m, s.WindSpeed30m, s.WindGustsSpeed, s.HumidityRelShelterAvg, s.Pressure, s.SunDuration, s.ShortWaveFromSkyAVG, s.SunIntAVG
        FROM Stg_FactMeteo s
        WHERE NOT EXISTS (
            SELECT 1 FROM FactMeteo f
            WHERE f.DateKey = s.DateKey 
              AND f.WeatherStationKey = s.WeatherStationKey
        );
        """
        conn.execute(text(sql))
        conn.execute(text("DROP TABLE Stg_FactMeteo"))
        print(f"FactMeteo succesvol geladen/geüpdatet met {len(df)} metingen!")