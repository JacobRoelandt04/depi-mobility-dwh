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

def load_fact_employee(csv_path: str, engine):
    df = pd.read_csv(csv_path, sep=';', dtype={'PersoneelsID': str})
    
    day_cols = [f'dag {i}' for i in range(1, 32)]
    df_melt = df.melt(id_vars=['PersoneelsID', 'periode'], value_vars=day_cols, var_name='dag', value_name='KmAmount')
    
    df_melt = df_melt.dropna(subset=['KmAmount'])
    df_melt['KmAmount'] = pd.to_numeric(df_melt['KmAmount'].astype(str).str.replace(',', '.'), errors='coerce')
    df_melt = df_melt[df_melt['KmAmount'] > 0].copy() # .copy() voorkomt memory waarschuwingen later
    
    maand_dict = {
        'jan': 1, 'feb': 2, 'mrt': 3, 'apr': 4, 'mei': 5, 'jun': 6,
        'jul': 7, 'aug': 8, 'sep': 9, 'okt': 10, 'nov': 11, 'dec': 12
    }
    
    maand_str = df_melt['periode'].str.slice(0, 3).str.lower()
    jaar_str = df_melt['periode'].str.slice(-2) # Pakt de laatste 2 karakters
    
    df_melt['month'] = maand_str.map(maand_dict)
    df_melt['year'] = 2000 + jaar_str.astype(int)
    df_melt['day'] = df_melt['dag'].str.slice(4).astype(int) 
    
    df_melt['valid_date'] = pd.to_datetime(df_melt[['year', 'month', 'day']], errors='coerce')
    df_melt = df_melt.dropna(subset=['valid_date'])
    
    df_melt['DateKey'] = df_melt['year'] * 10000 + df_melt['month'] * 100 + df_melt['day']
    
    log_message("Sleutels ophalen uit DimEmployee...", "INFO", tabs=1)
    try:
        df_emp = pd.read_sql_table('DimEmployee', engine, columns=['EmployeeKey', 'EmployeeID'])
        df_melt = df_melt.merge(df_emp, left_on='PersoneelsID', right_on='EmployeeID', how='inner')
    except ValueError:
        return
    
    log_message("Sleutels ophalen uit DimTransport...", "INFO", tabs=1)
    try:
        df_trans = pd.read_sql_table('DimTransport', engine, columns=['transportKey', 'name'])
        fiets_row = df_trans[df_trans['name'].str.lower().str.contains('fiets', na=False)]
        
        if not fiets_row.empty:
            t_key = int(fiets_row['transportKey'].iloc[0])
        else:
            log_message("FOUT: 'fiets' niet gevonden in DimTransport!", "FOUT", tabs=1)
            return
            
    except ValueError:
        log_message("FOUT: Tabel DimTransport bestaat niet of kon niet gelezen worden!", "FOUT", tabs=1)
        return
        
    df_melt['transportKey'] = t_key
    
    df_final = df_melt.groupby(['EmployeeKey', 'DateKey', 'transportKey'], as_index=False)['KmAmount'].sum()
    
    log_message("Controleren op bestaande entries in DWH...", "INFO", tabs=1)
    try:
        df_existing = pd.read_sql_table('FactEmployeeTravel', engine, columns=['EmployeeKey', 'DateKey', 'transportKey'])
        df_merged = df_final.merge(df_existing, on=['EmployeeKey', 'DateKey', 'transportKey'], how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError:
        df_new = df_final

    if df_new.empty:
        log_message("Geen nieuwe ritten gevonden.", "WAARSCHUWING", tabs=1)
        return

    log_message(f"{len(df_new)} records schrijven naar FactEmployeeTravel...", "INFO", tabs=1)
    
    df_new.to_sql('FactEmployeeTravel', engine, if_exists='append', index=False, chunksize=10000)
        
    log_message("FactEmployeeTravel geupdatet", "SUCCES", tabs=1)