import pandas as pd
from sqlalchemy import text
from db_config import get_engine

def load_dim_nmbs(csv_path: str, engine):
    """Laadt DimNMBSStation in de DWH (Upsert/Merge)"""
    df = pd.read_csv(csv_path)
    
    with engine.begin() as conn:
        df.to_sql('Stg_DimNMBSStation', conn, if_exists='replace', index=False)
        
        sql = """
        MERGE DimNMBSStation AS target
        USING Stg_DimNMBSStation AS source
        ON (target.NMBSStationKey = source.NMBSStationKey)
        WHEN MATCHED THEN
            UPDATE SET StationName = source.StationName, LocationKey = source.LocationKey
        WHEN NOT MATCHED THEN
            INSERT (NMBSStationKey, StationName, LocationKey)
            VALUES (source.NMBSStationKey, source.StationName, source.LocationKey);
        """
        conn.execute(text(sql))
        conn.execute(text("DROP TABLE Stg_DimNMBSStation"))


def load_fact_nmbs(csv_path: str, engine):
    """Laadt FactNMBSArrivals in de DWH (Insert Ignore Duplicates)"""
    
    # voorloopnullen in de stationscode
    df = pd.read_csv(csv_path, dtype={'NMBSStationKey': str})
    
    # duplicaten binnen het CSV-bestand weg
    df = df.drop_duplicates(subset=['NMBSStationKey', 'DateKey', 'TimeKey'])
    
    with engine.begin() as conn:
        df.to_sql('Stg_FactNMBSArrivals', conn, if_exists='replace', index=False)
        
        sql = """
        INSERT INTO FactNMBSArrivals (NMBSStationKey, DateKey, TimeKey, BlueBikeStationKey, ArrivalCount)
        SELECT s.NMBSStationKey, s.DateKey, s.TimeKey, s.BlueBikeStationKey, s.ArrivalCount
        FROM Stg_FactNMBSArrivals s
        WHERE NOT EXISTS (
            SELECT 1 FROM FactNMBSArrivals f
            WHERE f.NMBSStationKey = s.NMBSStationKey
              AND f.DateKey = s.DateKey
              AND f.TimeKey = s.TimeKey
        );
        """
        conn.execute(text(sql))
        conn.execute(text("DROP TABLE Stg_FactNMBSArrivals"))