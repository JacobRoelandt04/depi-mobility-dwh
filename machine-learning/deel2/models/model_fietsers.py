import pandas as pd
import numpy as np
import joblib
from sqlalchemy import text
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db import get_engine

#model laden:
MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "saved_models", "rf_fietsers.pkl")
model = joblib.load(MODEL_PATH)


def voorspel_fietsers(telpaal_naam: str, dagen: int) -> pd.DataFrame:
    #voorsepel aantal fietsers voor volgende x dagen
    #params:
        #telpaal_naam = naam v.d. telpaal (vb: Kruisem - Lange Aststraat)
        #dagen = aantal dagen vooruit (1 t.e.m. 7)

    engine = get_engine()

    #laatste 30 dagen ophalen als basis voor lag-features
    query = text("""
        SELECT TOP 30
            d.fullDate_alternate_key AS datum,
            f.Total_counts AS aantal_fietsers
        FROM FactCountings f
        JOIN DimCountingPoint cp ON f.Counting_point_key = cp.Counting_point_key
        JOIN DimDate d ON f.DateKey = d.DateKey
        WHERE cp.counting_point_name = :naam
        ORDER BY d.fullDate_alternate_key DESC
    """)

    df = pd.read_sql(query, engine, params={"naam":telpaal_naam})
    df["datum"] = pd.to_datetime(df["datum"])
    df = df.sort_values("datum").reset_index(drop=True)

    if df.empty:
        raise ValueError(f"Geen data gevonden voor telpaal: '{telpaal_naam}'. Controleer de naam.")
    

    resultaten = []

    for i in range(1, dagen +1):
        volgende_datum = df["datum"].iloc[-1] + pd.Timedelta(days=1)

        #features 
        lag_1  = df["aantal_fietsers"].iloc[-1]
        lag_7  = df["aantal_fietsers"].iloc[-7] if len(df) >= 7  else lag_1
        lag_14 = df["aantal_fietsers"].iloc[-14] if len(df) >= 14 else lag_1
        rolling_7  = df["aantal_fietsers"].iloc[-7:].mean()
        rolling_30 = df["aantal_fietsers"].iloc[-30:].mean()


        features = pd.DataFrame([{
            "dag_vd_week":  volgende_datum.dayofweek,
            "maand":        volgende_datum.month,
            "dag_vd_maand": volgende_datum.day,
            "jaar":         volgende_datum.year,
            "lag_1":        lag_1,
            "lag_7":        lag_7,
            "lag_14":       lag_14,
            "rolling_7":    rolling_7,
            "rolling_30":   rolling_30
        }])

        voorspelling = model.predict(features)[0] #eerste voorspelling halen uit array via 0 (en enige)
        resultaten.append({   #voegt dict toe aan resulaten met datum en afgeronde voorspelling --> voor uiteindlelijke output
            "datum": volgende_datum.date(),
            "voorspelling_fietsers": round(voorspelling)
        })

        # Voeg voorspelling toe als nieuwe rij voor volgende iteratie
        nieuwe_rij = pd.DataFrame([{
            "datum": volgende_datum,
            "aantal_fietsers": voorspelling
        }])
        df = pd.concat([df, nieuwe_rij], ignore_index=True)
        df = df.sort_values("datum").reset_index(drop=True)

    return pd.DataFrame(resultaten)

# Test
if __name__ == "__main__":
    result = voorspel_fietsers("Kruisem - Lange Aststraat", 3)
    print(result)
        