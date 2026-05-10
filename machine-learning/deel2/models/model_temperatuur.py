import pandas as pd
import sys, os
import joblib

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db import get_engine

#model laden:
BASE = os.path.dirname(os.path.dirname(__file__))
alle_modellen = joblib.load(os.path.join(BASE, "saved_models", "poly_temperatuur_alle_stations.joblib"))
#alle_modellen ==> dictionary elke sleutel (station_naam) heeft sub-dictionary

BESCHIKBARE_STATIONS = list(alle_modellen.keys()) #via keys gwn de namen van stations van de dict.



def voorspel_temperatuur(station_naam: str, dagen: int) -> pd.DataFrame:
    
    if station_naam not in alle_modellen:
        raise ValueError(f"Geen model voor '{station_naam}'. BESCHIKBAAR: {BESCHIKBARE_STATIONS}")
    
    model_data = alle_modellen[station_naam] #haalt sub dictionary op met opgegeven station
    model = model_data["model"] #getraint ML model
    poly = model_data["poly"] #Polynomiaal feature obj, van scikit-learn, voor features transformeren (vb hogere orde features)
    feature_columns = model_data["feature_columns"] #lijst met namen van kolommen die input voor model zijn (temp_prev vb)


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
    df["Temp_prev"] = df["TempAVG"].shift(1) #prev met shift 1 is 1 keer naar achter kijken
    df.dropna(inplace=True)


    laatste_rij = df[feature_columns].iloc[-1].copy()

    resultaten = [] #lege lijst voor voorspellingen op te slaan
    for i in range(1, dagen + 1): #loop vb 3 dagen ==> i = 1, 2 ,3
        X_next = poly.transform([laatste_rij]) #zet features om naar polynom. features (veel combinaties: vb: (x1², x1·x2, x2², ...))
        temp_pred = model.predict(X_next)[0] #lin reg model ==> voorspelt op basis van die features pak uit arr eerste
        datum = pd.Timestamp.today().normalize() + pd.Timedelta(days=i)# berekent datum van dag i --> zet die op 00:00 (das normalize)
        resultaten.append({ #voegt voorspelling toe aan lijst als dict. met datum en temp
            "datum": datum.date(),
            "voorspelling_temperatuur": round(float(temp_pred), 2) #afgerondo op 2 decimalen
        })
        laatste_rij["Temp_prev"] = temp_pred  #voorspelling voor dag 1 wordt time prev enzo --> output wordt input
    return pd.DataFrame(resultaten)

if __name__ == "__main__":
    print(voorspel_temperatuur("UCCLE", 3))
    print(voorspel_temperatuur("MELLE", 3))
    print(voorspel_temperatuur("ZEEBRUGGE", 3))