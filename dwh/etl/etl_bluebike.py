import pandas as pd
from sqlalchemy import text
from util import log_message

def load_dim_bluebike(csv_path: str, engine):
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
        log_message(f"Schrijven naar {csv_path.stem}...", "INFO", tabs=1)
        conn.execute(text(sql))
        log_message(f"{csv_path.stem} geupdatet", "SUCCES", tabs=1)
        
        # Staging tabel opruimen
        conn.execute(text("DROP TABLE Stg_DimBlueBikeStation"))

def load_fact_bluebike(csv_path: str, engine):
    """Laadt FactBlueBikeAvailability in de DWH (Insert Ignore Duplicates)"""
    df = pd.read_csv(csv_path)
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df = df.drop_duplicates(subset=['BlueBikeStationKey', 'DateKey', 'TimeKey'])
    
    with engine.begin() as conn:
        df.to_sql('Stg_FactBlueBikeAvailability', conn, if_exists='replace', index=False)
        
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
        log_message(f"Schrijven naar {csv_path.stem}...", "INFO", tabs=1)
        conn.execute(text(sql))
        log_message(f"{csv_path.stem} geupdatet", "SUCCES", tabs=1)
        conn.execute(text("DROP TABLE Stg_FactBlueBikeAvailability"))