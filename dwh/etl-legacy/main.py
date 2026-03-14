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
    print("START ETL PIPELINE")
    engine = get_engine()

    # Mappen instellen
    PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # Let op: we gebruiken nu je nieuwe V4 CSV "wasstraat" bestand!
    pad_telpalen = os.path.join(PROJECT_DIR, 'data', 'telpalen', 'telpalen_compleet_v4.csv')

    # Data direct inlezen
    df_verrijkte_telpalen = pd.read_csv(pad_telpalen, sep=';')

    # Voer ETL stappen uit in de juiste volgorde
    fill_DimDate(engine)
    fill_DimTime(engine)
    fill_DimLocation(engine, df_verrijkte_telpalen)
    
    # FIX: we geven alleen nog maar de engine en de verrijkte data mee!
    fill_DimCountingPoint(engine, df_verrijkte_telpalen)
    
    print("ETL PIPELINE SUCCESVOL AFGEROND!")

if __name__ == "__main__":
    run_pipeline()