import pandas as pd
from sqlalchemy import text
from db_config import get_engine

engine = get_engine()

def load_dim_bluebike(csv_path: str):
    """Laadt DimBlueBikeStation in de DWH (Upsert/Merge)"""
    df = pd.read_csv(csv_path)
    
    with engine.begin() as conn:
        # Staging tabel
        df.to_sql('Stg_DimBlueBikeStation', conn, if_exists='replace', index=False)
        
        # Merge data
        sql = """
        MERGE DimBlueBikeStation AS target
        USING Stg_DimBlueBikeStation AS source
        ON (target.BlueBikeStationKey = source.BlueBikeStationKey)
        WHEN MATCHED THEN
            UPDATE SET 
                Name = source.Name, Address = source.Address,
                Latitude = source.Latitude, Longitude = source.Longitude,
                Capacity = source.Capacity, MinRate = source.MinRate,
                MinRateEbike = source.MinRateEbike, LocationKey = source.LocationKey
        WHEN NOT MATCHED THEN
            INSERT (BlueBikeStationKey, Name, Address, Latitude, Longitude, Capacity, MinRate, MinRateEbike, LocationKey)
            VALUES (source.BlueBikeStationKey, source.Name, source.Address, source.Latitude, source.Longitude, source.Capacity, source.MinRate, source.MinRateEbike, source.LocationKey);
        """
        conn.execute(text(sql))
        
        # Staging tabel opruimen
        conn.execute(text("DROP TABLE Stg_DimBlueBikeStation"))

def load_fact_bluebike(csv_path: str):
    """Laadt FactBlueBikeAvailability in de DWH (Insert Ignore Duplicates)"""
    df = pd.read_csv(csv_path)
    
    with engine.begin() as conn:
        df.to_sql('Stg_FactBlueBikeAvailability', conn, if_exists='replace', index=False)
        
        # Enkel invoegen als combinatie Station, Datum en Tijd niet bestaat in db
        sql = """
        INSERT INTO FactBlueBikeAvailability (BlueBikeStationKey, DateKey, TimeKey, AvailableBikes, AvailableEBikes, RentedBikes)
        SELECT s.BlueBikeStationKey, s.DateKey, s.TimeKey, s.AvailableBikes, s.AvailableEBikes, s.RentedBikes
        FROM Stg_FactBlueBikeAvailability s
        WHERE NOT EXISTS (
            SELECT 1 FROM FactBlueBikeAvailability f
            WHERE f.BlueBikeStationKey = s.BlueBikeStationKey
              AND f.DateKey = s.DateKey
              AND f.TimeKey = s.TimeKey
        );
        """
        conn.execute(text(sql))
        conn.execute(text("DROP TABLE Stg_FactBlueBikeAvailability"))