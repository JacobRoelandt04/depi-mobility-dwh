import pandas as pd
from sqlalchemy import text

def load_dim_employee(csv_path: str, engine):
    """Laadt de unieke werknemers in DimEmployee"""
    print(f"Loading DimEmployee from {csv_path}...")
    
    # string bij postcode om voorlopende nullen te behouden
    df_bron = pd.read_csv(csv_path, sep=';', dtype={'PersoneelsID': str, 'Postcode of postcode groep': str})
    
    # unieke werknemers isoleren
    df_final = df_bron.drop_duplicates(subset=['PersoneelsID']).copy()
    
    df_final = df_final.rename(columns={
        'PersoneelsID': 'EmployeeID',
        'Entiteit': 'Faculty/Departement',
        'Hoofdcampus': 'Main Campus',
        'Postcode of postcode groep': 'Zipcode'
    })
    
    # LocationKey komt uit db zelf, kan mogelijks later ook nog uit csv gelezen worden
    db_locaties = pd.read_sql("SELECT LocationKey, Zipcode FROM DimLocation", engine)
    
    # Koppel de werknemer aan de juiste LocationKey via de postcode
    df_final = df_final.merge(db_locaties, on='Zipcode', how='inner')
    
    kolommen = ['EmployeeID', 'Faculty/Departement', 'Main Campus', 'LocationKey']
    df_final = df_final[kolommen]
    
    with engine.begin() as conn:
        # Staging tabel
        df_final.to_sql('Stg_DimEmployee', conn, if_exists='replace', index=False)
        
        sql = """
        INSERT INTO DimEmployee (EmployeeID, [Faculty/Departement], [Main Campus], LocationKey)
        SELECT s.EmployeeID, s.[Faculty/Departement], s.[Main Campus], s.LocationKey
        FROM Stg_DimEmployee s
        WHERE NOT EXISTS (
            SELECT 1 FROM DimEmployee d
            WHERE d.EmployeeID = s.EmployeeID
        );
        """
        conn.execute(text(sql))
        conn.execute(text("DROP TABLE Stg_DimEmployee"))
        
        print(f"DimEmployee succesvol aangevuld met {len(df_final)} werknemers!")