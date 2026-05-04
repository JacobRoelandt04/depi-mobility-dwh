import pandas as pd
import sys, os
import numpy as np
import joblib

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db import get_engine

#model laden:
BASE = os.path.dirname(os.path.dirname(__file__))
model_data = joblib.load(os.path.join(BASE, "saved_models", "poly_temperatuur.joblib"))
model = model_data["model"]
poly = model_data["poly"]
feature_columns = model_data["feature_columns"]



def voorspel_temperatuur(station_naam: str, dagen: int) -> pd.DataFrame:
    
    engine = get_engine()

    df = pd.read_sql(f"""
        SELECT * FROM FactMeteo m 
        JOIN DimWeatherStation w ON m.WeatherStationKey = w.WeatherStationKey 
        WHERE w.Name = '{station_naam}'
    """, engine)


    df.drop(columns=["WindSpeed10m", "SunIntAVG", "TempSoilAVG50cm", "SunDuration",
                     "WeatherStationKey", "WeatherStationID", "Name", "Point",
                     "Latitude", "Longitude", "Altitude", "LocationKey"],
            inplace=True, errors="ignore")
    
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