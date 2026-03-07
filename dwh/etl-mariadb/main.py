import sys
import os
import pandas as pd
from sqlalchemy import create_engine

# VS Code Play-knop fix
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Haal je functies binnen (zorg dat deze bestanden ook in etl-mariadb staan!)
from dim_location import fill_DimLocation
from dim_counting_point import fill_DimCountingPoint
from dim_date_time import fill_DimDate, fill_DimTime # (Vergeet deze niet als je ze hebt!)

import os
from sqlalchemy import create_engine
# Tip: Installeer lokaal even 'pip install python-dotenv' als je dit lokaal test
try:
    from dotenv import load_dotenv
    load_dotenv() # Dit laadt jouw lokale wachtwoorden in als je thuis test
except ImportError:
    pass # Op de server draait dit gewoon door zonder errors

def get_engine():
    # Haal de gegevens op exact zoals je vriend doet! 
    # (Als de variabele niet bestaat, pakt hij de standaardwaarde na de komma)
    user = os.getenv("DB_USER", "root")          # Standaard 'root' voor jou lokaal
    password = os.getenv("DB_PASS", "")          # Vul tussen de "" lokaal je root ww in als fallback
    host = os.getenv("DB_HOST", "localhost")
    database = os.getenv("DB_NAME", "DWH")  # Of "DWH", afhankelijk van jullie database naam

    # Bouw de SQLAlchemy string dynamisch op met die variabelen (f-string)
    connectionString = f"mysql+pymysql://{user}:{password}@{host}:3306/{database}"
    
    return create_engine(connectionString)

def run_pipeline():
    print("START ETL PIPELINE SPRINT 1 (MARIADB VERSIE)")
    engine = get_engine()

    # Mappen instellen (gaat van etl-mariadb -> dwh -> hoofdmap)
    PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # We gebruiken je ultieme V4 wasstraat-CSV!
    pad_telpalen = os.path.join(PROJECT_DIR, 'data', 'telpalen', 'telpalen_compleet_v4.csv')

    try:
        df_verrijkte_telpalen = pd.read_csv(pad_telpalen, sep=';')
    except FileNotFoundError:
        print(f"Kan het bestand niet vinden op pad: {pad_telpalen}")
        return

    # Voer ETL stappen uit
    fill_DimDate(engine)
    fill_DimTime(engine)
    fill_DimLocation(engine, df_verrijkte_telpalen)
    fill_DimCountingPoint(engine, df_verrijkte_telpalen)
    
    print("ETL PIPELINE SUCCESVOL AFGEROND!")

if __name__ == "__main__":
    run_pipeline()