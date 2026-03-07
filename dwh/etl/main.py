import sys
import os
import pandas as pd
from sqlalchemy import create_engine

# VS Code Play-knop fix
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from dim_date_time import fill_DimDate, fill_DimTime
from dim_location import fill_DimLocation
from dim_counting_point import fill_DimCountingPoint

def get_engine():
    connectionString = "mssql+pyodbc://@MSI/fietsDWH?trusted_connection=yes&driver=ODBC+Driver+17+for+SQL+Server"
    return create_engine(connectionString)

def run_pipeline():
    print("START ETL PIPELINE SPRINT 1")
    engine = get_engine()

    PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    pad_telpalen = os.path.join(PROJECT_DIR, 'data', 'telpalen', 'verrijkte_telpalen_v3.csv')
    map_datas = os.path.join(PROJECT_DIR, 'data', 'telpalen', 'telpalendatas')

    try:
        df_verrijkte_telpalen = pd.read_csv(pad_telpalen, sep=';')
    except FileNotFoundError:
        print(f" Kan het bestand niet vinden op pad: {pad_telpalen}")
        return

    # Voer ETL uit
    fill_DimDate(engine)
    fill_DimTime(engine)
    fill_DimLocation(engine, df_verrijkte_telpalen)
    
    # Geef de map mee aan je functie!
    fill_DimCountingPoint(engine, df_verrijkte_telpalen, map_datas)
    
    print("ETL PIPELINE SUCCESVOL AFGEROND!")

if __name__ == "__main__":
    run_pipeline()