import pandas as pd
import sys, os
import joblib

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db import get_engine

#model laden:
BASE = os.path.dirname(os.path.dirname(__file__))
alle_modellen = joblib.load(os.path.join(BASE, "saved_models", "poly_temperatuur_alle_stations.joblib"))

BESCHIKBARE_STATIONS = list(alle_modellen.keys())



def voorspel_temperatuur(station_naam: str, dagen: int) -> pd.DataFrame:
    
    if station_naam not in alle_modellen:
        raise ValueError(f"Geen model voor '{station_naam}'. BESCHIKBAAR: {BESCHIKBARE_STATIONS}")
    
    model_data = alle_modellen[station_naam]
    model = model_data["model"]
    poly = model_data["poly"]
    feature_columns = model_data["feature_columns"]


    engine = get_engine()
    df = pd.read_sql(f"""
        SELECT * FROM FactMeteo m 
        JOIN DimWeatherStation w ON m.WeatherStationKey = w.WeatherStationKey 
        WHERE w.Name = '{station_naam}'
    """, engine)


    df.drop(columns=["WindSpeed10m", "SunIntAVG", "TempSoilAVG50cm", "SunDuration",
                     "WeatherStationKey", "WeatherStationID", "Name", "Point",
                     "Latitude", "Longitude", "Altitude", "LocationKey",
                     "TempGrassPt100AVG", "TempSoilAVG", "TempSoilAVG5cm",
                     "TempSoilAVG10cm", "TempSoilAVG20cm", "WindSpeed30m",
                     "WindGustsSpeed", "HumidityRelShelterAvg", "Pressure",
                     "ShortWaveFromSkyAVG"], inplace=True, errors="ignore")
    df.dropna(inplace=True)
    df = df.sort_values("DateKey")
    df["Temp_prev"] = df["TempAVG"].shift(1)
    df.dropna(inplace=True)


    laatste_rij = df[feature_columns].iloc[-1].copy()

    resultaten = []
    for i in range(1, dagen + 1):
        X_next = poly.transform([laatste_rij])
        temp_pred = model.predict(X_next)[0]
        datum = pd.Timestamp.today().normalize() + pd.Timedelta(days=i)
        resultaten.append({
            "datum": datum.date(),
            "voorspelling_temperatuur": round(float(temp_pred), 2)
        })
        laatste_rij["Temp_prev"] = temp_pred
    return pd.DataFrame(resultaten)

if __name__ == "__main__":
    print(voorspel_temperatuur("UCCLE", 3))
    print(voorspel_temperatuur("MELLE", 3))
    print(voorspel_temperatuur("ZEEBRUGGE", 3))