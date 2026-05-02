import pandas as pd
import sys, os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def voorspel_bluebike(station_naam: str, dagen: int) -> pd.DataFrame:
    """
    PLACEHOLDER — wordt ingevuld door groepsgenoot (Analyse 2.3)
    
    Parameters:
        station_naam: naam van het blue-bike station
        dagen: aantal dagen vooruit (1 t.e.m. 7)
    """
    resultaten = []
    for i in range(1, dagen + 1):
        datum = pd.Timestamp.today().normalize() + pd.Timedelta(days=i)
        resultaten.append({
            "datum": datum.date(),
            "voorspelling_bluebikes": None  # in te vullen door groepsgenoot
        })
    return pd.DataFrame(resultaten)

if __name__ == "__main__":
    print(voorspel_bluebike("Mechelen Station", 3))