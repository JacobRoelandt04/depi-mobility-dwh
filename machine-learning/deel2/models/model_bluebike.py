import pandas as pd
import os, sys
import joblib

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Klasse registreren zodat joblib hem kan vinden
import bluebike_forecaster_class
sys.modules['__main__'].BlueBikeForecaster = bluebike_forecaster_class.BlueBikeForecaster

from db import get_engine
from bluebike_forecaster_class import BlueBikeForecaster


#model laden:
BASE = os.path.dirname(os.path.dirname(__file__))
forecaster = joblib.load(os.path.join(BASE, "saved_models", "bluebike_forecaster.joblib"))  #holt winters triple exponential smoothing

#klasse in andere bestand gekopieerd

def voorspel_bluebike(station_naam: str, dagen: int) -> pd.DataFrame:
    
    #voorspel aantal verhuringen voor volgende x dagen
    #params:
        #station_naam: naam van blue bike station
        #dagen: aantal dagen vooruit (1 tot 7)

    df = forecaster.forecast(station_naam, dagen)
    return pd.DataFrame([{
        "datum":r["date"].date(),
        "voorspelling_bluebikes":round(float(r["predicted_rentals"]))
    } for _, r in df.iterrows()]) 
# df.iterrows = returnt tuples ==> rij index negeert met _, en r rows ==> data als Series
# voor elke rij r maakt het een dictionary met "datum" (r["date"]) en voorspelling bluebikes
#resutl is lijst van deze dict ==> en maakt dataframe van boven via -> pd.DataFrame



if __name__ == "__main__":
    print(voorspel_bluebike("Leuven Station Tiensevest", 3))