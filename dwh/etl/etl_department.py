import pandas as pd
from util import log_message

def load_dim_department(csv_path, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df = pd.read_csv(csv_path, usecols=['Entiteit']).rename(columns={"Entiteit": "DepartmentName"})

    df['DepartmentName'] = df['DepartmentName'].astype(str).str.strip()

    log_message("Duplicaten voorkomen...", "INFO", tabs=1)
    df = df.drop_duplicates()

    try:
        log_message("Bestaande entries in DWH opzoeken...", "INFO", tabs=1)
        df_existing = pd.read_sql_table('DimDepartment', engine, columns=['DepartmentName'])
        df_merged = df.merge(df_existing, on='DepartmentName', how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError as e:
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        df_new = df

    if not df_new.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_new),tabs=1)
        log_message("Schrijven naar DimDepartment...", "INFO", tabs=1)
        df_new.to_sql('DimDepartment', engine, if_exists='append', index=False)
        log_message("DimDepartment geupdatet", "SUCCES", tabs=1)
    else:
        log_message("Geen nieuwe entries", "INFO", tabs=1)
        return

def load_fact_department(csv_path, engine):
    log_message(f"{csv_path.name}...", "LADEN", tabs=1)
    df = pd.read_csv(csv_path)

    df['DateKey'] = df['JAAR'].astype(int) * 10000 + df['MAAND'].astype(int) * 100 + 1
    
    df['Entiteit'] = df['Entiteit'].astype(str).str.strip()
    df = df.rename(columns={'aantal': 'NumberOfEmployees'})

    try:
        log_message("Sleutels ophalen uit DimDepartment...", "INFO", tabs=1)
        df_dim = pd.read_sql_table('DimDepartment', engine, columns=['DepartmentKey', 'DepartmentName'])
        df_dim['DepartmentName'] = df_dim['DepartmentName'].astype(str).str.strip()
    except ValueError as e:
        log_message(f"Kon Sleutels niet uit DimDepartement halen: {e}", "FOUT", tabs=1)
        return

    df = df.merge(df_dim, left_on='Entiteit', right_on='DepartmentName', how='inner')

    if df.empty:
        log_message("Merge mislukt", "FOUT", tabs=1)
        return

    df = df.drop_duplicates(subset=['DepartmentKey', 'DateKey'])

    df_final = df[['DepartmentKey', 'DateKey', 'NumberOfEmployees']]

    try:
        log_message("Bestaande entries in DWH opzoeken...", "INFO", tabs=1)
        df_existing = pd.read_sql_table('FactDepartment', engine, columns=['DepartmentKey', 'DateKey'])
        df_merged = df_final.merge(df_existing, on=['DepartmentKey', 'DateKey'], how='left', indicator=True)
        df_new = df_merged[df_merged['_merge'] == 'left_only'].drop(columns=['_merge'])
    except ValueError as e:
        log_message(f"Bestaande entries ophalen mislukt: {e}", "FOUT", tabs=1)
        df_new = df_final

    if not df_new.empty:
        log_message("Nieuwe entries", "RESULTAAT", result=len(df_new), tabs=1)
        log_message("Schrijven naar FactDepartment...", "INFO", tabs=1)
        df_new.to_sql('FactDepartment', engine, if_exists='append', index=False)
        log_message("FactDepartment geupdatet", "SUCCES", tabs=1)
    else:
        log_message("Geen nieuwe entries", "INFO", tabs=1)