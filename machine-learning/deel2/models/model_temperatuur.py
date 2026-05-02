import pandas as pd
import sys, os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def voorspel_temperatuur(station_naam: str, dagen: int) -> pd.DataFrame:
    """
    PLACEHOLDER — wordt ingevuld door groepsgenoot (Analyse 2.2)
    
    Parameters:
        station_naam: naam van het meetstation
        dagen: aantal dagen vooruit (1 t.e.m. 7)
    """
    resultaten = []
    for i in range(1, dagen + 1):
        datum = pd.Timestamp.today().normalize() + pd.Timedelta(days=i)
        resultaten.append({
            "datum": datum.date(),
            "voorspelling_temperatuur": None  # in te vullen door groepsgenoot
        })
    return pd.DataFrame(resultaten)

if __name__ == "__main__":
    print(voorspel_temperatuur("Melle", 3))