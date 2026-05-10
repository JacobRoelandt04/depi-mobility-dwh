import sqlalchemy
from sqlalchemy import create_engine
from dotenv import load_dotenv
import urllib
import os
from sqlalchemy import text

# Laad .env
load_dotenv(
    r"c:\HoGent\Jaar3\Sem2\DEP\data-engineering-project-i-2025-2026-dep-g07\.env",
    override=True
)

def get_engine():
    DB_USER = os.getenv("DB_USER")
    DB_PASS = urllib.parse.quote_plus(os.getenv("DB_PASS"))
    DB_HOST = os.getenv("DB_HOST")
    DB_NAME = os.getenv("DB_NAME")

    return create_engine(
        f"mssql+pyodbc://{DB_USER}:{DB_PASS}@{DB_HOST}/{DB_NAME}"
        "?driver=ODBC+Driver+17+for+SQL+Server"
    )


#halen beschikbare locaties dynamisch uit

def get_telpalen() -> list:
    engine = get_engine()
    query = text("SELECT counting_point_name FROM DimCountingPoint ORDER BY counting_point_name")
    with engine.connect() as conn:
        result = conn.execute(query)
        return [row[0] for row in result]

def get_weerstations() -> list:
    engine = get_engine()
    query = text("SELECT Name FROM DimWeatherStation ORDER BY Name")
    with engine.connect() as conn:
        result = conn.execute(query)
        return [row[0] for row in result]

def get_bluebike_stations() -> list:
    engine = get_engine()
    query = text("SELECT Name FROM DimBlueBikeStation ORDER BY Name")
    with engine.connect() as conn:
        result = conn.execute(query)
        return [row[0] for row in result]