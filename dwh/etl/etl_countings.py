import pandas as pd
from sqlalchemy import text
from db_config import get_engine

engine = get_engine()

def load_dim_counting_point(csv_path: str):
    """Laadt de unieke telpalen in DimCountingPoint (Upsert)"""
    print(f"Loading DimCountingPoint from {csv_path}...")
    
    # puntkomma separator gebruiken
    df_bron = pd.read_csv(csv_path, sep=';', low_memory=False)
    
    # Unieke palen identificeren
    df_final = df_bron.drop_duplicates(subset=['id']).copy()

    # Foreign Key LocationKey ophalen
    db_locaties = pd.read_sql("SELECT LocationKey, Zipcode, Municipality FROM DimLocation", engine)
    df_final['PostalCode'] = df_final['PostalCode'].astype(str)
    db_locaties['Zipcode'] = db_locaties['Zipcode'].astype(str)
    
    df_final = df_final.merge(db_locaties, left_on=['PostalCode', 'Municipality'], right_on=['Zipcode', 'Municipality'], how='inner')

    df_final = df_final.rename(columns={
        'id': 'counting_point_id', 'customId': 'custom_id', 'name': 'counting_point_name',
        'firstData': 'First_data', 'latitude': 'Latitude', 'longitude': 'Longitude', 
        'granularity': 'Granularity', 'directional': 'Directional', 'domain_id': 'Domain_id',
        'domain_name': 'Domain_name', 'description': 'Description', 'directionNameIN': 'Direction_name_in',
        'directionNameOUT': 'Direction_name_out'
    })

    df_final['First_data'] = pd.to_datetime(df_final['First_data'], errors='coerce', utc=True).dt.date
    df_final['Directional'] = df_final['Directional'].apply(lambda x: 1 if str(x).lower() in ['true', '1', 'yes'] else 0)

    kolommen = ['counting_point_id', 'custom_id', 'counting_point_name', 'Latitude', 'Longitude', 
                'First_data', 'Granularity', 'Directional', 'Direction_name_in', 'Direction_name_out', 
                'Domain_id', 'Domain_name', 'Description', 'LocationKey']
    df_final = df_final[kolommen]

    with engine.begin() as conn:
        df_final.to_sql('Stg_DimCountingPoint', conn, if_exists='replace', index=False)
        
        sql = """
        MERGE DimCountingPoint AS target
        USING Stg_DimCountingPoint AS source
        ON (target.counting_point_id = source.counting_point_id)
        WHEN MATCHED THEN
            UPDATE SET 
                custom_id = source.custom_id, counting_point_name = source.counting_point_name,
                Latitude = source.Latitude, Longitude = source.Longitude, First_data = source.First_data,
                Granularity = source.Granularity, Directional = source.Directional,
                Direction_name_in = source.Direction_name_in, Direction_name_out = source.Direction_name_out,
                Domain_id = source.Domain_id, Domain_name = source.Domain_name, 
                Description = source.Description, LocationKey = source.LocationKey
        WHEN NOT MATCHED THEN
            INSERT (counting_point_id, custom_id, counting_point_name, Latitude, Longitude, First_data, Granularity, Directional, Direction_name_in, Direction_name_out, Domain_id, Domain_name, Description, LocationKey)
            VALUES (source.counting_point_id, source.custom_id, source.counting_point_name, source.Latitude, source.Longitude, source.First_data, source.Granularity, source.Directional, source.Direction_name_in, source.Direction_name_out, source.Domain_id, source.Domain_name, source.Description, source.LocationKey);
        """
        conn.execute(text(sql))
        conn.execute(text("DROP TABLE Stg_DimCountingPoint"))


def load_fact_countings(csv_path: str):
    """Laadt de metingen in FactCountings (Insert Negeren)"""
    print(f"Loading FactCountings from {csv_path}...")
    df_bron = pd.read_csv(csv_path, sep=';', low_memory=False)

    df_dim_counting = pd.read_sql("SELECT Counting_point_key, counting_point_id FROM DimCountingPoint", engine)
    
    df_fact = df_bron.copy()
    
    df_fact = df_fact.dropna(subset=['totalCounts'])
    
    df_fact['date_registration'] = pd.to_datetime(df_fact['date_registration'], errors='coerce')
    df_fact = df_fact.dropna(subset=['date_registration'])
    df_fact['DateKey'] = df_fact['date_registration'].dt.strftime('%Y%m%d').astype(int)
    
    df_fact['id'] = df_fact['id'].astype(str)
    df_dim_counting['counting_point_id'] = df_dim_counting['counting_point_id'].astype(str)
    df_fact = df_fact.merge(df_dim_counting, left_on='id', right_on='counting_point_id', how='inner')
    
    df_fact = df_fact[['Counting_point_key', 'DateKey', 'directionINCounts', 'directionOUTCounts', 'totalCounts']]
    df_fact.columns = ['Counting_point_key', 'DateKey', 'Direction_in_counts', 'Direction_out_counts', 'Total_counts']

    with engine.begin() as conn:
        df_fact.to_sql('Stg_FactCountings', conn, if_exists='replace', index=False)
        
        sql = """
        INSERT INTO FactCountings (Counting_point_key, DateKey, Direction_in_counts, Direction_out_counts, Total_counts)
        SELECT s.Counting_point_key, s.DateKey, s.Direction_in_counts, s.Direction_out_counts, s.Total_counts
        FROM Stg_FactCountings s
        WHERE NOT EXISTS (
            SELECT 1 FROM FactCountings f
            WHERE f.Counting_point_key = s.Counting_point_key
              AND f.DateKey = s.DateKey
        );
        """
        conn.execute(text(sql))
        conn.execute(text("DROP TABLE Stg_FactCountings"))