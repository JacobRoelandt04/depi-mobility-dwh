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


def fill_DimTime_pandas(engine):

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


def fill_DimDate_pandas(engine):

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








if __name__ == "__main__":
    engine = get_engine()
    fill_DimDate_pandas(engine)
    fill_DimTime_pandas(engine)
