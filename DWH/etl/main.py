import pandas as pd
import requests
import time
from sqlalchemy import create_engine, text
import holidays

#db connectie
def get_engine():
    connectionString = f"mssql+pyodbc://@MSI/fietsDWH?trusted_connection=yes&driver=ODBC+Driver+17+for+SQL+Server"
    engine= create_engine(connectionString)
    return engine





def fill_DimTime(engine):

    try:
        aantal = pd.read_sql("SELECT COUNT(*) as count FROM DWH.DimTime", engine).iloc[0]['count']
        if aantal >= 1440:
            print("  DimTime was al perfect gevuld met 1440 rijen. Overslaan!")
            return # Stop de functie hier, ga niet verder!
    except:
        pass

    print('DimTime maken')

    tijden = pd.date_range("00:00", "23:59", freq="min")

    df_time = pd.DataFrame({
        'fullTime': tijden.time,
        'hour': tijden.hour,
        'minute': tijden.minute,
        'AM_PM': tijden.strftime('%p'), #geeft AM of PM
        'hour12' : tijden.strftime('%I').astype(int) #12u formaat
    })

    df_time.to_sql('DimTime', con=engine, schema='DWH', if_exists='append', index=False)
    print("dimTime successvol opgevuldddd")





def fill_DimDate(engine):

    # 1. CHECK: Zit de kalender al in de database?
    try:
        aantal = pd.read_sql("SELECT COUNT(*) as count FROM DWH.DimDate", engine).iloc[0]['count']
        if aantal > 1000: 
            print("   DimDate was al netjes gevuld. Overslaan!")
            return # Stop de functie hier!
    except:
        pass

    print('DimDate maken')

    datums = pd.date_range(start="2016-01-01", end="2030-12-31")  
    df_date = pd.DataFrame({
        'fullDate_alternate_key' : datums
    })  

    df_date['DateKey'] = df_date['fullDate_alternate_key'].dt.strftime('%Y%m%d').astype(int)
    df_date['day_of_month'] = df_date['fullDate_alternate_key'].dt.day
    df_date['english_dayname_of_week'] = df_date['fullDate_alternate_key'].dt.day_name()

    dagen_nl = {'Monday': 'Maandag', 'Tuesday': 'Dinsdag', 'Wednesday': 'Woensdag', 
                'Thursday': 'Donderdag', 'Friday': 'Vrijdag', 'Saturday': 'Zaterdag', 'Sunday': 'Zondag'}
    df_date['dutch_dayname_of_week'] = df_date['english_dayname_of_week'].map(dagen_nl)
    
    df_date['day_of_week'] = df_date['fullDate_alternate_key'].dt.dayofweek + 1 # 1=Maandag, 7=Zondag
    df_date['day_of_week_in_month'] = (df_date['day_of_month'] - 1) // 7 + 1
    df_date['day_of_week_in_year'] = df_date['fullDate_alternate_key'].dt.isocalendar().week
    df_date['day_of_quarter'] = df_date['fullDate_alternate_key'].dt.dayofyear - pd.PeriodIndex(df_date['fullDate_alternate_key'], freq='Q').start_time.dayofyear + 1
    df_date['day_of_year'] = df_date['fullDate_alternate_key'].dt.dayofyear
    df_date['week_of_month'] = df_date['day_of_week_in_month']
    df_date['week_of_quarter'] = (df_date['day_of_quarter'] - 1) // 7 + 1
    df_date['week_of_year'] = df_date['fullDate_alternate_key'].dt.isocalendar().week
    df_date['month'] = df_date['fullDate_alternate_key'].dt.month
    df_date['english_month_name'] = df_date['fullDate_alternate_key'].dt.month_name()
    
    # Vertaal maanden naar Nederlands
    maanden_nl = {'January': 'Januari', 'February': 'Februari', 'March': 'Maart', 'April': 'April',
                  'May': 'Mei', 'June': 'Juni', 'July': 'Juli', 'August': 'Augustus', 
                  'September': 'September', 'October': 'Oktober', 'November': 'November', 'December': 'December'}
    df_date['dutch_month_name'] = df_date['english_month_name'].map(maanden_nl)
    
    df_date['month_of_quarter'] = (df_date['month'] - 1) % 3 + 1
    df_date['quarter'] = df_date['fullDate_alternate_key'].dt.quarter
    df_date['quarter_name'] = 'Q' + df_date['quarter'].astype(str)
    df_date['Year'] = df_date['fullDate_alternate_key'].dt.year
    df_date['month_year'] = df_date['fullDate_alternate_key'].dt.strftime('%B %Y')
    df_date['MMYYYY'] = df_date['fullDate_alternate_key'].dt.strftime('%m%Y')


    
    be_holidays = holidays.BE(years=range(2016, 2031))
    df_date['is_holiday'] = df_date['fullDate_alternate_key'].apply(
        lambda x: 1 if x in be_holidays or x.dayofweek >= 5 else 0
    )

        
    df_date.to_sql('DimDate', con=engine, schema='DWH', if_exists='append', index=False)
    print("DimDate succesvol opgevulddd")


def fill_DimLocation(engine, df_bron):
    print('locaties controleren, maken en of updaten')

    #unieke locaties uit meegegeven df
    df_loc = df_bron[['PostalCode', 'Municipality', 'MainMunicipality', 'Province']].drop_duplicates()

    #check welke locaties al in db zitten
    try:
        bestaande_locs = pd.read_sql("SELECT PostalCode, Municipality FROM DWH.DimLocation", engine)

        df_nieuw_loc = df_loc.merge(bestaande_locs, on=['PostalCode', 'Municipality'], how='left', indicator=True)
        df_nieuw_loc = df_nieuw_loc[df_nieuw_loc['_merge'] == 'left_only'].drop(columns=['_merge'])

    except Exception:
        df_nieuw_loc = df_loc

    if not df_nieuw_loc.empty:
        df_nieuw_loc.to_sql('DimLocation', con=engine, schema='DWH', if_exists='append', index=False)
        print(f"  {len(df_nieuw_loc)} nieuwe locaties toegevoegd!")
    else:
        print(' Geen locaties gevonden.')



def fill_DimCountingPoint(engine, df_bron):
    print('countingPoint controleren en vullen')

    #haal alle locaties (met nieuwe FK) uit DWH
    db_locaties = pd.read_sql("SELECT LocationKey, PostalCode, Municipality FROM DWH.DimLocation", engine)

    #eerst omzetten naar string voor merge Anders is er error
    df_bron['PostalCode'] = df_bron['PostalCode'].astype(str)
    db_locaties['PostalCode'] = db_locaties['PostalCode'].astype(str)

    #Vlookup: LocationKey plakken aan telpalen in pd
    df_palen = df_bron.merge(db_locaties, on=['PostalCode', 'Municipality'], how='inner')

    #hernoem kolommen:
    df_palen = df_palen.rename(columns={
        'id': 'counting_point_id', 'customId': 'custom_id', 'name': 'counting_point_name',
        'firstData': 'First_data', 'latitude': 'Latitude', 'longitude': 'Longtitude', 
        'granularity': 'Granularity', 'directional': 'Directional', 'domain_id': 'Domain_id',
        'domain_name': 'Domain_name', 'description': 'Description'
    })


    #selecteer kolommen nodig voor sql , MET FK
    kolommen_voor_sql = [
        'counting_point_id', 'custom_id', 'counting_point_name', 'Latitude', 'Longtitude', 
        'First_data', 'Granularity', 'Directional', 'Domain_id', 'Domain_name', 
        'Description', 'LocationKey'
    ]

    for col in kolommen_voor_sql:
        if col not in df_palen.columns:
            df_palen[col] = None

    df_final = df_palen[kolommen_voor_sql]

    #check dubbels:
    try:
        bestaande_palen = pd.read_sql("SELECT counting_point_id FROM DWH.DimCountingPoint", engine)
        df_final = df_final[~df_final['counting_point_id'].isin(bestaande_palen['counting_point_id'])]
    except Exception:
        pass


    #fix voor die timezone '2017-09-26 00:00:00+02:00' --> die +2 enzo
    df_final['First_data'] = pd.to_datetime(df_final['First_data'], utc=True, errors='coerce').dt.tz_convert(None)


    if not df_final.empty:
        df_final.to_sql('DimCountingPoint', con=engine, schema='DWH', if_exists='append', index=False)
        print(f"    {len(df_final)} nieuwe telpalen toegevoegd!")
    else:
        print("    Alle telpalen stonden al in de DWH.")






if __name__ == "__main__":
    engine = get_engine()

    pad_telpalen = 'data/verrijkte_telpalen_v2.csv'
    df_verrijkte_telpalen = pd.read_csv(pad_telpalen, sep=';')

    fill_DimDate(engine)
    fill_DimTime(engine)

    fill_DimLocation(engine, df_verrijkte_telpalen)
    fill_DimCountingPoint(engine, df_verrijkte_telpalen)


