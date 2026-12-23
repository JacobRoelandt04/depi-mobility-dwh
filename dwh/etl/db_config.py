import os
import socket
import warnings
import urllib.parse
from sqlalchemy.exc import SAWarning
from sqlalchemy import create_engine
from dotenv import load_dotenv, find_dotenv
from util import log_message

# Negeer waarschuwingen
warnings.filterwarnings('ignore', category=SAWarning, message='.*Unrecognized server version info.*')

load_dotenv(find_dotenv())

# Systemen die driver 18 nodig hebben: hostname toevoegen aan ODBC18_HOSTNAMES in .env
DRIVER_18_HOSTNAMES = {h.strip() for h in os.getenv("ODBC18_HOSTNAMES", "").split(",") if h.strip()}

DB_USER = os.getenv("DB_USER", "sa")
DB_PASS = os.getenv("DB_PASS")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_NAME = os.getenv("DB_NAME", "DWH")

# URL-Encode wachtwoord
encoded_pass = urllib.parse.quote_plus(DB_PASS)

if socket.gethostname() in DRIVER_18_HOSTNAMES:
    DRIVER = 18
    CONNECTION_STRING = f"mssql+pyodbc://{DB_USER}:{encoded_pass}@{DB_HOST}/{DB_NAME}?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes"
else:
    DRIVER = 17
    CONNECTION_STRING = f"mssql+pyodbc://{DB_USER}:{encoded_pass}@{DB_HOST}/{DB_NAME}?driver=ODBC+Driver+17+for+SQL+Server"

def get_engine():
    log_message(f"ODBC Driver {DRIVER} wordt gebruikt", "INFO")
    return create_engine(CONNECTION_STRING, fast_executemany=True)