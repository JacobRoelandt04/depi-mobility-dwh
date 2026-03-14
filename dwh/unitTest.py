import os
import unittest
import pandas as pd
from sqlalchemy import create_engine
from dotenv import load_dotenv

class TestDataImport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Databaseconfiguratie
        load_dotenv()
        user = os.getenv("DB_USER")
        password = os.getenv("DB_PASS")
        host = os.getenv("DB_HOST")
        database = os.getenv("DB_NAME")

        # CSV-bestanden
        cls.bluebike_file = '../../repository/data/bluebike/DimBlueBikeStation.csv'
        cls.nmbs_file = '../../repository/data/nmbs/nmbs.csv'
        cls.weerdata_file = '../..repository/data/weerdata/wekelijkseWeerdata.csv'
        cls.fietsvergoedingen_file = '../../repository/data/gmail_Fietsvergoedingen/gevalideerde_aanvragen.csv'

        # Databaseconnectie
        connection_url = f"mysql+pymysql://{user}:{password}@{host}:3306/{database}"
        engine = create_engine(connection_url)
        cls.connection = engine.connect()
        cls.cursor = cls.connection.connection.cursor()

    @classmethod
    def tearDownClass(cls):
        # Sluit de databaseconnectie
        if hasattr(cls, 'connection') and cls.connection:
            cls.cursor.close()
            cls.connection.close()

    def test_bluebike_data_import(self):
        # Lees het CSV-bestand
        df = pd.read_csv(self.bluebike_file)

        # Controleer of het bestand niet leeg is
        self.assertFalse(df.empty, "Het BlueBike CSV-bestand is leeg.")

        # Controleer of de data correct is geïmporteerd in de database
        query = "SELECT COUNT(*) FROM DimBlueBikeStation"
        self.cursor.execute(query)
        count = self.cursor.fetchone()[0]

        # Controleer of het aantal records in de database overeenkomt met het CSV-bestand
        self.assertEqual(count, len(df), "Aantal records in DimBlueBikeStation komt niet overeen.")

    def test_nmbs_data_import(self):
        # Lees het CSV-bestand
        df = pd.read_csv(self.nmbs_file)

        # Controleer of het bestand niet leeg is
        self.assertFalse(df.empty, "Het NMBS CSV-bestand is leeg.")

        # Controleer of de data correct is geïmporteerd in de database
        query = "SELECT COUNT(*) FROM DimNMBSStation"
        self.cursor.execute(query)
        count = self.cursor.fetchone()[0]

        # Controleer of het aantal records in de database overeenkomt met het CSV-bestand
        self.assertEqual(count, len(df), "Aantal records in DimNMBSStation komt niet overeen.")

    def test_weerdata_import(self):
        # Lees het CSV-bestand
        df = pd.read_csv(self.weerdata_file)

        # Controleer of het bestand niet leeg is
        self.assertFalse(df.empty, "Het weerdata CSV-bestand is leeg.")

        # Controleer of de data correct is geïmporteerd in de database
        query = "SELECT COUNT(*) FROM wekelijkseWeerdata"
        self.cursor.execute(query)
        count = self.cursor.fetchone()[0]

        # Controleer of het aantal records in de database overeenkomt met het CSV-bestand
        self.assertEqual(count, len(df), "Aantal records in wekelijkseWeerdata komt niet overeen.")

    def test_fietsvergoedingen_import(self):
        # Lees het CSV-bestand
        df = pd.read_csv(self.fietsvergoedingen_file)

        # Controleer of het bestand niet leeg is
        self.assertFalse(df.empty, "Het fietsvergoedingen CSV-bestand is leeg.")

        # Controleer of de data correct is geïmporteerd in de database
        query = "SELECT COUNT(*) FROM gevalideerde_aanvragen"
        self.cursor.execute(query)
        count = self.cursor.fetchone()[0]

        # Controleer of het aantal records in de database overeenkomt met het CSV-bestand
        self.assertEqual(count, len(df), "Aantal records in gevalideerde_aanvragen komt niet overeen.")

if __name__ == '__main__':
    unittest.main()
