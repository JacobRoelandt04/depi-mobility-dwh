import os
import socket
import warnings
import urllib.parse
from sqlalchemy.exc import SAWarning
from sqlalchemy import create_engine
from dotenv import load_dotenv, find_dotenv
from util import log_message

# als je driver 18 nodig hebt, voeg je hostname van je systeem hier toe
DRIVER_EIGHTTEEN_ALLOWED_HOSTNAMES = {"project-vm", "laptop"}

# Negeer waarschuwingen
warnings.filterwarnings('ignore', category=SAWarning, message='.*Unrecognized server version info.*')

load_dotenv(find_dotenv())
DB_USER = os.getenv("DB_USER", "sa")
DB_PASS = os.getenv("DB_PASS")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_NAME = os.getenv("DB_NAME", "DWH")

# URL-Encode wachtwoord
encoded_pass = urllib.parse.quote_plus(DB_PASS)

if socket.gethostname() in DRIVER_EIGHTTEEN_ALLOWED_HOSTNAMES:
    DRIVER = 18
    CONNECTION_STRING = f"mssql+pyodbc://{DB_USER}:{encoded_pass}@{DB_HOST}/{DB_NAME}?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes"
else:
    DRIVER = 17
    CONNECTION_STRING = f"mssql+pyodbc://{DB_USER}:{encoded_pass}@{DB_HOST}/{DB_NAME}?driver=ODBC+Driver+17+for+SQL+Server"

def get_engine():
    log_message(f"ODBC Driver {DRIVER} wordt gebruikt", "INFO")
    return create_engine(CONNECTION_STRING, fast_executemany=True)