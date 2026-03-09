import sys
import os
import pandas as pd
from sqlalchemy import create_engine

# VS Code Play-knop fix
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from dim_location import fill_DimLocation
from dim_counting_point import fill_DimCountingPoint
from dim_date_time import fill_DimDate, fill_DimTime 
from fact_countings import fill_FactCountings
from fact_meteo import main

def get_engine():
    # Dit haalt de veilige wachtwoorden uit de VM 'venv'
    user = os.getenv("DB_USER", "dwh")           
    password = os.getenv("DB_PASS", "pwd")       
    host = os.getenv("DB_HOST", "localhost")     # Op de VM zelf klopt localhost perfect!
    database = os.getenv("DB_NAME", "DWH")  

    connectionString = f"mysql+pymysql://{user}:{password}@{host}:3306/{database}"
    return create_engine(connectionString)

def run_pipeline():
    print(" START ETL PIPELINE SPRINT 1 (MARIADB OP VM)")
    engine = get_engine()

    PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    pad_telpalen = os.path.join(PROJECT_DIR, 'data', 'telpalen', 'telpalen_compleet_v4.csv')

    try:
        df_verrijkte_telpalen = pd.read_csv(pad_telpalen, sep=';')
    except FileNotFoundError:
        print(f" Kan het bestand niet vinden op pad: {pad_telpalen}")
        return

    # Voer ETL stappen uit in de juiste volgorde (DimLocation eerst voor de Foreign Keys!)
    fill_DimDate(engine)
    fill_DimTime(engine)
    fill_DimLocation(engine, df_verrijkte_telpalen)
    fill_DimCountingPoint(engine, df_verrijkte_telpalen)
    fill_FactCountings(engine, df_verrijkte_telpalen)

    
    
    print(" ETL PIPELINE SUCCESVOL AFGEROND!")

if __name__ == "__main__":
    run_pipeline()
