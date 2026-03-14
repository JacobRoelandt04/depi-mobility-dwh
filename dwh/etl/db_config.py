import os
import warnings
import urllib.parse
from sqlalchemy.exc import SAWarning
from sqlalchemy import create_engine
from dotenv import load_dotenv

# Negeer waarschuwingen
warnings.filterwarnings('ignore', category=SAWarning, message='.*Unrecognized server version info.*')

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
env_path = os.path.join(project_root, ".env")

load_dotenv(env_path)
DB_USER = os.getenv("DB_USER", "sa")
DB_PASS = os.getenv("DB_PASS")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_NAME = os.getenv("DB_NAME", "DWH")

# URL-Encode wachtwoord
encoded_pass = urllib.parse.quote_plus(DB_PASS)

#driver 18
#CONNECTION_STRING = f"mssql+pyodbc://{DB_USER}:{encoded_pass}@{DB_HOST}/{DB_NAME}?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes"

#dit is driver 17 dit werkt bij mij
CONNECTION_STRING = f"mssql+pyodbc://{DB_USER}:{encoded_pass}@{DB_HOST}/{DB_NAME}?driver=ODBC+Driver+17+for+SQL+Server"


def get_engine():
    return create_engine(CONNECTION_STRING, fast_executemany=True)