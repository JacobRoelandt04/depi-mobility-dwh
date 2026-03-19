import pandas as pd
from util import log_message

def load_dim_employee(csv_path, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df_bron = pd.read_csv(csv_path, sep=';', dtype={'PersoneelsID': str, 'Postcode of postcode groep': str})
    
    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df_final = df_bron.drop_duplicates(subset=['PersoneelsID']).copy()
    
    df_final['Entiteit'] = df_final['Entiteit'].astype(str).str.strip()
    df_final['Postcode of postcode groep'] = df_final['Postcode of postcode groep'].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
    
    df_final = df_final.rename(columns={
        'PersoneelsID': 'EmployeeID',
        'Hoofdcampus': 'Main Campus',
        'Postcode of postcode groep': 'Zipcode'
    })
    
    try:
        log_message("LocationKeys uit DimLocation halen...", "INFO", tabs=1)
        db_locaties = pd.read_sql_table('DimLocation', engine, columns=['LocationKey', 'Zipcode'])
        db_locaties['Zipcode'] = db_locaties['Zipcode'].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
    except ValueError as e:
        log_message(f"Kon LocationKey niet uit DimLocation halen: {e}", "FOUT", tabs=1)
        return
        
    df_final = df_final.merge(db_locaties, on='Zipcode', how='inner')
    
    try:
        log_message("DepartmentKeys uit DimDepartment halen...", "INFO", tabs=1)
        db_departments = pd.read_sql_table('DimDepartment', engine, columns=['DepartmentKey', 'DepartmentName'])
        db_departments['DepartmentName'] = db_departments['DepartmentName'].astype(str).str.strip()
    except ValueError as e:
        log_message(f"Kon DepartmentKey niet uit DimDepartment halen: {e}", "FOUT", tabs=1)
        return
        
    df_final = df_final.merge(db_departments, left_on='Entiteit', right_on='DepartmentName', how='inner')
    df_final = df_final.rename(columns={'DepartmentKey': 'DepartementKey'})
    
    kolommen = ['EmployeeID', 'DepartementKey', 'Main Campus', 'LocationKey']
    df_final = df_final[kolommen]
    
    try:
        log_message("Bestaande entries in DWH opzoeken...", "INFO", tabs=1)
        df_existing = pd.read_sql_table('DimEmployee', engine, columns=['EmployeeID'])
        df_existing['EmployeeID'] = df_existing['EmployeeID'].astype(str).str.strip()
        df_final['EmployeeID'] = df_final['EmployeeID'].astype(str).str.strip()
        df_merged = df_final.merge(df_existing, on='EmployeeID', how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError as e:
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        df_new = df_final

    if not df_new.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_new), tabs=1)
        log_message("Schrijven naar DimEmployee...", "INFO", tabs=1)
        df_new.to_sql('DimEmployee', engine, if_exists='append', index=False)
        log_message("DimEmployee geupdatet", "SUCCES", tabs=1)
    else:
        log_message("Geen nieuwe entries", "INFO", tabs=1)

def load_fact_employee_travel(csv_path, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)    
    df = pd.read_csv(csv_path, sep=';', dtype={'PersoneelsID': str})
    
    day_cols = [f'dag {i}' for i in range(1, 32)]
    df_melt = df.melt(id_vars=['PersoneelsID', 'periode'], value_vars=day_cols, var_name='dag', value_name='KmAmount')
    
    df_melt = df_melt.dropna(subset=['KmAmount'])
    df_melt = df_melt[df_melt['KmAmount'].astype(str).str.strip() != '']
    df_melt['KmAmount'] = df_melt['KmAmount'].astype(str).str.replace(',', '.').astype(float)
    df_melt = df_melt[df_melt['KmAmount'] > 0]
    
    maand_dict = {
        'jan': 1, 'feb': 2, 'mrt': 3, 'apr': 4, 'mei': 5, 'jun': 6,
        'jul': 7, 'aug': 8, 'sep': 9, 'okt': 10, 'nov': 11, 'dec': 12
    }
    
    df_melt[['maand_str', 'jaar_str']] = df_melt['periode'].str.split('/', expand=True)
    df_melt['month'] = df_melt['maand_str'].str.lower().map(maand_dict)
    df_melt['year'] = 2000 + df_melt['jaar_str'].astype(int)
    df_melt['day'] = df_melt['dag'].str.replace('dag ', '').astype(int)
    
    df_melt['date_str'] = df_melt['year'].astype(str) + '-' + df_melt['month'].astype(str).str.zfill(2) + '-' + df_melt['day'].astype(str).str.zfill(2)
    df_melt['valid_date'] = pd.to_datetime(df_melt['date_str'], format='%Y-%m-%d', errors='coerce')
    df_melt = df_melt.dropna(subset=['valid_date'])
    df_melt['DateKey'] = df_melt['valid_date'].dt.strftime('%Y%m%d').astype(int)
    
    log_message("Sleutels ophalen uit DimEmployee...", "INFO", tabs=1)
    try:
        df_emp = pd.read_sql_table('DimEmployee', engine, columns=['EmployeeKey', 'EmployeeID'])
        df_emp['EmployeeID'] = df_emp['EmployeeID'].astype(str).str.strip()
        df_melt['PersoneelsID'] = df_melt['PersoneelsID'].astype(str).str.strip()
    except ValueError as e:
        log_message(f"Kon sleutels niet uit DimEmployee halen: {e}", "FOUT", tabs=1)
        return
        
    df_melt = df_melt.merge(df_emp, left_on='PersoneelsID', right_on='EmployeeID', how='inner')
    
    try:
        log_message("Sleutels ophalen uit DimTransport...", "INFO", tabs=1)
        df_trans = pd.read_sql_table('DimTransport', engine, columns=['transportKey', 'name'])
        fiets_row = df_trans[df_trans['name'].str.lower().str.contains('fiets')]
        t_key = int(fiets_row['transportKey'].iloc[0]) if not fiets_row.empty else 1
    except ValueError as e:
        log_message(f"Kon sleutels niet uit DimTransport halen: {e}", "FOUT", tabs=1)
        return
        
    df_melt['transportKey'] = t_key
    
    df_final = df_melt.groupby(['EmployeeKey', 'DateKey', 'transportKey'], as_index=False)['KmAmount'].sum()
    
    try:
        log_message("Bestaande entries in DWH opzoeken...", "INFO", tabs=1)
        df_existing = pd.read_sql_table('FactEmployeeTravel', engine, columns=['EmployeeKey', 'DateKey', 'transportKey'])
        df_merged = df_final.merge(df_existing, on=['EmployeeKey', 'DateKey', 'transportKey'], how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError as e:
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        df_new = df_final

    if not df_new.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_new), tabs=1)
        log_message("Schrijven naar FactEmployeeTravel...", "INFO", tabs=1)
        df_new.to_sql('FactEmployeeTravel', engine, if_exists='append', index=False)
        log_message("DimEmployee geupdatet", "SUCCES", tabs=1)
    else:
        log_message("Geen nieuwe entries", "INFO", tabs=1)
        return