import pandas as pd
import os
import sys
import numpy as np

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db import get_engine
from sqlalchemy import text



def get_daily_rentals(engine, station_name):
    sql = text("""
    SELECT f.DateKey, f.TimeKey, f.RentedBikes
    FROM FactBlueBikeAvailability f
    JOIN DimBlueBikeStation d ON f.BlueBikeStationKey = d.BlueBikeStationKey
    WHERE d.Name = :name
    ORDER BY f.DateKey, f.TimeKey
    """)

    df = pd.read_sql(sql, engine, params={"name":station_name})
    df["Date"] = pd.to_datetime(df["DateKey"], format="%Y%m%d")
    df["rentals"] = df["RentedBikes"].diff().clip(lower=0)

    snapshots_per_day = df.groupby("Date").size().rename("snapshots")
    daily = df.groupby("Date")["rentals"].sum().to_frame()
    daily = daily.join(snapshots_per_day)
    daily = daily[daily["snapshots"] >= 200]
    return daily["rentals"].asfreq("D")


def voorspel_bluebike(station_naam: str, dagen: int) -> pd.DataFrame:
    
    #voorspel aantal verhuringen voor volgende x dagen
    #params:
        #station_naam: naam van blue bike station
        #dagen: aantal dagen vooruit (1 tot 7)

    engine = get_engine()
    series = get_daily_rentals(engine, station_naam).dropna()

    last_date = series.index.max()
    future_dates = pd.date_range(
        last_date + pd.Timedelta(days=1),
        periods=dagen,
        freq="D"
    )

    resultaten = []
    for d in future_dates:
        #naive voorspeller ==> zoek zelfde weekdag vorige week
        pred = None
        for weeks in [1, 2, 3]:
            ref = d - pd.Timedelta(days=7 * weeks)
            if ref in series.index:
                pred = series[ref]
                break
        if pred is None:
            same = series[series.index.weekday == d.weekday()]
            pred = same.mean() if len(same) else 0

        resultaten.append({
            "datum": d.date(),
            "voorspelling_bluebikes": round(float(pred))
        })
    return pd.DataFrame(resultaten)

if __name__ == "__main__":
    print(voorspel_bluebike("Leuven Station Tiensevest", 3))