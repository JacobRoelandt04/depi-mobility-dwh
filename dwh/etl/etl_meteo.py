import pandas as pd
from sqlalchemy import text
from db_config import get_engine

engine = get_engine()

def load_fact_meteo(csv_path: str):
    """Laadt de wekelijkse weerdata in FactMeteo"""
    
    df = pd.read_csv(csv_path)
    
    # Converteer timestamp naar Integer DateKey (YYYYMMDD)
    df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
    df = df.dropna(subset=['timestamp'])
    df['DateKey'] = df['timestamp'].dt.strftime('%Y%m%d').astype(int)
    
    # Haal WeatherStationKey op
    df_stations = pd.read_sql("SELECT WeatherStationKey, WeatherStationID FROM DimWeatherStation", engine)
    
    # Koppel de tabellen via de exacte hoofdletter-kolom uit de CSV
    df = df.merge(df_stations, left_on='FID', right_on='WeatherStationID', how='inner')
    
    mapping = {
        'FID': 'FID',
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
        INSERT INTO FactMeteo (FID, DateKey, WeatherStationKey, PrecipQuantity, TempAVG, TempMax, TempMin, TempGrassPt100AVG, TempSoilAVG, TempSoilAVG5cm, TempSoilAVG10cm, TempSoilAVG20cm, TempSoilAVG50cm, WindSpeed10m, WindSpeed30m, WindGustsSpeed, HumidityRelShelterAvg, Pressure, SunDuration, ShortWaveFromSkyAVG, SunIntAVG)
        SELECT s.FID, s.DateKey, s.WeatherStationKey, s.PrecipQuantity, s.TempAVG, s.TempMax, s.TempMin, s.TempGrassPt100AVG, s.TempSoilAVG, s.TempSoilAVG5cm, s.TempSoilAVG10cm, s.TempSoilAVG20cm, s.TempSoilAVG50cm, s.WindSpeed10m, s.WindSpeed30m, s.WindGustsSpeed, s.HumidityRelShelterAvg, s.Pressure, s.SunDuration, s.ShortWaveFromSkyAVG, s.SunIntAVG
        FROM Stg_FactMeteo s
        WHERE NOT EXISTS (
            SELECT 1 FROM FactMeteo f
            WHERE f.DateKey = s.DateKey 
              AND f.WeatherStationKey = s.WeatherStationKey
        );
        """
        conn.execute(text(sql))
        conn.execute(text("DROP TABLE Stg_FactMeteo"))