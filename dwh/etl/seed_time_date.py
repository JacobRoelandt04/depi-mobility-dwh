import pandas as pd
import requests
from sqlalchemy import text

def fill_DimTime(engine):
    """Vult de DimTime tabel voor elke minuut van de dag"""
    try:
        # Check of tabel al gevuld is
        aantal = pd.read_sql("SELECT COUNT(*) as count FROM DimTime", engine).iloc[0]['count']
        if aantal >= 1440:
            print("   DimTime was al perfect gevuld. Overslaan!")
            return 
    except Exception as e:
        print(f"   [INFO] Kon DimTime niet checken (misschien tabel leeg?): {e}")

    print("   DimTime genereren...")
    tijden = pd.date_range("00:00:00", "23:59:59", freq="min")
    df_time = pd.DataFrame({
        'time_key': tijden.strftime('%H%M%S').astype(int), 
        'fullTime': tijden.strftime('%H:%M:%S'), 
        'hour': tijden.hour,
        'minute': tijden.minute,
        'AM_PM': tijden.strftime('%p'),
        'hour12' : tijden.strftime('%I').astype(int)
    })

    df_time.to_sql('DimTime', con=engine, if_exists='append', index=False)
    print("   DimTime succesvol opgevuld via Pandas!")


def fill_DimDate(engine):
    """Vult de DimDate tabel volledig zonder NULL-waarden door alle kolommen te berekenen"""
    try:
        aantal = pd.read_sql("SELECT COUNT(*) as count FROM DimDate", engine).iloc[0]['count']
        if aantal > 1000: 
            print("   DimDate was al gevuld. Overslaan!")
            return 
    except:
        pass

    print("   Belgische feestdagen ophalen...")
    belgische_feestdagen = set()
    for jaar in range(2016, 2031):
        try:
            res = requests.get(f"https://date.nager.at/api/v3/PublicHolidays/{jaar}/BE", timeout=5)
            if res.status_code == 200:
                for holiday in res.json(): 
                    belgische_feestdagen.add(holiday['date'])
        except: 
            continue

    print("   DimDate genereren met alle velden...")
    datums = pd.date_range(start="2015-01-01", end="2030-12-31")
    df_date = pd.DataFrame({'fullDate_alternate_key': datums})

    # Basis velden
    df_date['DateKey'] = df_date['fullDate_alternate_key'].dt.strftime('%Y%m%d').astype(int)
    df_date['day_of_month'] = df_date['fullDate_alternate_key'].dt.day
    
    # Namen en Vertalingen
    df_date['english_dayname_of_week'] = df_date['fullDate_alternate_key'].dt.day_name()
    dagen_nl = {'Monday': 'maandag', 'Tuesday': 'dinsdag', 'Wednesday': 'woensdag', 'Thursday': 'donderdag', 'Friday': 'vrijdag', 'Saturday': 'zaterdag', 'Sunday': 'zondag'}
    df_date['dutch_dayname_of_week'] = df_date['english_dayname_of_week'].map(dagen_nl)
    
    # Dag nummers en berekeningen
    df_date['day_of_week'] = df_date['fullDate_alternate_key'].dt.dayofweek + 1
    df_date['day_of_week_in_month'] = (df_date['day_of_month'] - 1) // 7 + 1
    df_date['day_of_week_in_year'] = df_date['day_of_week'] # In veel modellen is dit gelijk aan day_of_week
    df_date['day_of_year'] = df_date['fullDate_alternate_key'].dt.dayofyear
    
    # Kwartaal dag berekening (day_of_quarter)
    def get_day_of_quarter(d):
        quarter_start = pd.Timestamp(year=d.year, month=((d.month - 1) // 3) * 3 + 1, day=1)
        return (d - quarter_start).days + 1
    df_date['day_of_quarter'] = df_date['fullDate_alternate_key'].apply(get_day_of_quarter)

    # Week berekeningen
    df_date['week_of_month'] = (df_date['day_of_month'] - 1) // 7 + 1
    df_date['week_of_year'] = df_date['fullDate_alternate_key'].dt.isocalendar().week.astype(int)
    df_date['week_of_quarter'] = df_date.apply(lambda row: ((row['day_of_quarter'] - 1) // 7) + 1, axis=1)

    # Maand en Jaar velden
    df_date['month'] = df_date['fullDate_alternate_key'].dt.month
    df_date['english_month_name'] = df_date['fullDate_alternate_key'].dt.month_name()
    maanden_nl = {'January': 'januari', 'February': 'februari', 'March': 'maart', 'April': 'april', 'May': 'mei', 'June': 'juni', 'July': 'juli', 'August': 'augustus', 'September': 'september', 'October': 'oktober', 'November': 'november', 'December': 'december'}
    df_date['dutch_month_name'] = df_date['english_month_name'].map(maanden_nl)
    df_date['month_of_quarter'] = (df_date['month'] - 1) % 3 + 1
    
    df_date['Year'] = df_date['fullDate_alternate_key'].dt.year
    df_date['month_year'] = df_date['fullDate_alternate_key'].dt.strftime('%m-%Y')
    df_date['MMYYYY'] = df_date['fullDate_alternate_key'].dt.strftime('%m%Y')
    
    # Kwartaal velden
    df_date['quarter'] = df_date['fullDate_alternate_key'].dt.quarter
    df_date['quarter_name'] = 'Q' + df_date['quarter'].astype(str)
    
    # Holiday & Weekend logica
    df_date['is_holiday'] = df_date['fullDate_alternate_key'].apply(
        lambda x: 1 if (x.strftime('%Y-%m-%d') in belgische_feestdagen) or (x.dayofweek >= 5) else 0
    )

    # Forceer types voor SQL Server
    df_date['fullDate_alternate_key'] = pd.to_datetime(df_date['fullDate_alternate_key']).dt.date

    # Wegschrijven naar DB
    df_date.to_sql('DimDate', con=engine, if_exists='append', index=False)
    print("   DimDate succesvol gevuld ZONDER NULL-waarden!")


def check_and_seed_time_date(engine):
    """Hoofdfunctie die wordt aangeroepen vanuit main.py"""
    fill_DimTime(engine)
    fill_DimDate(engine)