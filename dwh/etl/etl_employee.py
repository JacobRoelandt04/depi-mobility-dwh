import pandas as pd
from util import log_message

def load_dim_employee(csv_path: str, engine):
    df_bron = pd.read_csv(csv_path, sep=';', dtype={'PersoneelsID': str, 'Postcode of postcode groep': str})
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df_final = df_bron.drop_duplicates(subset=['PersoneelsID']).copy()
    
    df_final = df_final.rename(columns={
        'PersoneelsID': 'EmployeeID',
        'Entiteit': 'Faculty/Departement',
        'Hoofdcampus': 'Main Campus',
        'Postcode of postcode groep': 'Zipcode'
    })
    
    log_message("LocationKey entries opzoeken in DWH...", "INFO", tabs=1)
    try:
        db_locaties = pd.read_sql_table('DimLocation', engine, columns=['LocationKey', 'Zipcode'])
    except ValueError:
        return
        
    df_final = df_final.merge(db_locaties, on='Zipcode', how='inner')
    
    kolommen = ['EmployeeID', 'Faculty/Departement', 'Main Campus', 'LocationKey']
    df_final = df_final[kolommen]
    
    log_message("Schrijven naar DimEmployee...", "INFO", tabs=1)
    try:
        df_existing = pd.read_sql_table('DimEmployee', engine, columns=['EmployeeID'])
        df_merged = df_final.merge(df_existing, on='EmployeeID', how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError:
        df_new = df_final

    if not df_new.empty:
        df_new.to_sql('DimEmployee', engine, if_exists='append', index=False)
        
    log_message("DimEmployee geupdatet", "SUCCES", tabs=1)