import csv
import pymysql
from datetime import datetime
import os
from dotenv import load_dotenv, dotenv_values

# Databaseconfiguratie
load_dotenv()
conn = pymysql.connect(
    host=os.getenv("host"),
    user=os.getenv("dwh"),
    password=os.getenv("password"),
    database=os.getenv("database"),
    port=int(os.getenv("port")),
    )

# CSV-bestand inlezen
csv_file = 'all.csv'

# Functie om timestamp om te zetten naar DateKey (YYYYMMDD)
def timestamp_to_datekey(timestamp_str):
    dt = datetime.strptime(timestamp_str, '%Y-%m-%dT%H:%M:%S')
    return int(dt.strftime('%Y%m%d'))


# Verbinding maken met de database
def connect_to_db():
    try:
        conn = pymysql.connect(host,user,password,database,port)
        return conn
    except pymysql.Error as e:
        print(f"Fout bij verbinden met database: {e}")
        return None

def get_weatherstationkey(conn, weatherstation_id):
    cursor = conn.cursor()
    try:
        sql = "SELECT WeatherStationKey FROM DimWeatherStation WHERE WeatherStationId = %s"
        cursor.execute(sql, (weatherstation_id,))
        result = cursor.fetchone()
        if result:
            return result[0]
        else:
            print(f"Geen WeatherStationKey gevonden voor WeatherStationId: {weatherstation_id}")
            return None
    except pymysql.Error as e:
        print(f"Fout bij ophalen WeatherStationKey: {e}")
        return None

# Data in de database invoegen
def insert_data(conn, data):
    cursor = conn.cursor()
    try:
        for row in data:
            # Waarden uit de CSV
            fid = row['FID']
            timestamp = row['timestamp']
            code = row['code']
            precip_quantity = float(row['precip_quantity']) if row['precip_quantity'] else None
            temp_avg = float(row['temp_avg']) if row['temp_avg'] else None
            temp_max = float(row['temp_max']) if row['temp_max'] else None
            temp_min = float(row['temp_min']) if row['temp_min'] else None
            temp_grass_pt100_avg = float(row['temp_grass_pt100_avg']) if row['temp_grass_pt100_avg'] else None
            temp_soil_avg = float(row['temp_soil_avg']) if row['temp_soil_avg'] else None
            temp_soil_avg_5cm = float(row['temp_soil_avg_5cm']) if row['temp_soil_avg_5cm'] else None
            temp_soil_avg_10cm = float(row['temp_soil_avg_10cm']) if row['temp_soil_avg_10cm'] else None
            temp_soil_avg_20cm = float(row['temp_soil_avg_20cm']) if row['temp_soil_avg_20cm'] else None
            temp_soil_avg_50cm = float(row['temp_soil_avg_50cm']) if row['temp_soil_avg_50cm'] else None
            wind_speed_10m = float(row['wind_speed_10m']) if row['wind_speed_10m'] else None
            wind_speed_avg_30m = float(row['wind_speed_avg_30m']) if row['wind_speed_avg_30m'] else None
            wind_gusts_speed = float(row['wind_gusts_speed']) if row['wind_gusts_speed'] else None
            humidity_rel_shelter_avg = float(row['humidity_rel_shelter_avg']) if row['humidity_rel_shelter_avg'] else None
            pressure = float(row['pressure']) if row['pressure'] else None
            sun_duration = float(row['sun_duration']) if row['sun_duration'] else None
            short_wave_from_sky_avg = float(row['short_wave_from_sky_avg']) if row['short_wave_from_sky_avg'] else None
            sun_int_avg = float(row['sun_int_avg']) if row['sun_int_avg'] else None

            # DateKey en WeatherStationKey bepalen
            datekey = timestamp_to_datekey(timestamp)

            weatherstationkey = get_weatherstationkey(conn, code)
            if weatherstationkey is None:
                print(f"WeatherStationKey niet gevonden voor WeatherStationId: {weatherstation_id}. Rij wordt overgeslagen.")
                skipped_rows += 1
                continue


            # SQL-query
            sql = """
            INSERT INTO FactMeteo (
                FID, DateKey, WeatherStationKey, PrecipQuantity, TempAVG, TempMax, TempMin,
                TempGrassPt100AVG, TempSoilAVG, TempSoilAVG5cm, TempSoilAVG10cm, TempSoilAVG20cm,
                TempSoilAVG50cm, WindSpeed10m, WindSpeed30m, WindGustsSpeed, HumidityRelShelterAvg,
                Pressure, SunDuration, ShortWaveFromSkyAVG, SunIntAVG
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """

            cursor.execute(sql, (
                fid, datekey, weatherstationkey, precip_quantity, temp_avg, temp_max, temp_min,
                temp_grass_pt100_avg, temp_soil_avg, temp_soil_avg_5cm, temp_soil_avg_10cm,
                temp_soil_avg_20cm, temp_soil_avg_50cm, wind_speed_10m, wind_speed_avg_30m,
                wind_gusts_speed, humidity_rel_shelter_avg, pressure, sun_duration,
                short_wave_from_sky_avg, sun_int_avg
            ))
        conn.commit()
        print("Data succesvol in database geïmporteerd!")
    except pymysql.Error as e:
        conn.rollback()
        print(f"Fout bij invoegen van data: {e}")

# Hoofdprogramma
def fill_meteo():
    conn = connect_to_db()
    if conn:
        try:
            with open(csv_file, mode='r') as file:
                reader = csv.DictReader(file)
                data = [row for row in reader]
            insert_data(conn, data)
        finally:
            conn.close()


fill_meteo()
