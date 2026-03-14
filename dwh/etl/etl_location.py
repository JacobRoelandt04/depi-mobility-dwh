import pandas as pd
from sqlalchemy import text
from db_config import get_engine

engine = get_engine()

def load_dim_location(csv_path: str):
    """Laadt DimLocation in de DWH (Upsert/Merge)"""
    df = pd.read_csv(csv_path)
    
    with engine.begin() as conn:
        # Staging tabel
        df.to_sql('Stg_DimLocation', conn, if_exists='replace', index=False)
        
        # Merge data
        sql = """
        MERGE DimLocation AS target
        USING Stg_DimLocation AS source
        ON (target.LocationKey = source.LocationKey)
        WHEN MATCHED THEN
            UPDATE SET 
                Zipcode = source.Zipcode,
                Province = source.Province,
                MainMunicipality = source.MainMunicipality,
                Municipality = source.Municipality
        WHEN NOT MATCHED THEN
            INSERT (LocationKey, Zipcode, Province, MainMunicipality, Municipality)
            VALUES (source.LocationKey, source.Zipcode, source.Province, source.MainMunicipality, source.Municipality);
        """
        conn.execute(text(sql))
        
        # Staging tabel opruimen
        conn.execute(text("DROP TABLE Stg_DimLocation"))