import pandas as pd
import requests

def fill_DimTime(engine):
    try:
        # Check de nieuwe tabelnaam 'DimTime'
        aantal = pd.read_sql("SELECT COUNT(*) as count FROM DimTime", engine).iloc[0]['count']
        if aantal >= 1440:
            print("   DimTime was al perfect gevuld met 1440 rijen. Overslaan!")
            return 
    except Exception:
        pass

    print('   DimTime maken...')

    tijden = pd.date_range("00:00", "23:59", freq="min")

    df_time = pd.DataFrame({
        # Je DDL vraagt om een expliciete time_key (INT, HHMMSS formaat)
        'time_key': tijden.strftime('%H%M%S').astype(int), 
        'fullTime': tijden.time,
        'hour': tijden.hour,
        'minute': tijden.minute,
        'AM_PM': tijden.strftime('%p'),
        'hour12' : tijden.strftime('%I').astype(int)
    })

    # Opslaan in de nieuwe tabel 'DimTime'
    df_time.to_sql('DimTime', con=engine, if_exists='append', index=False)
    print("     DimTime succesvol opgevuld!")


def fill_DimDate(engine):
    try:
        # Check de nieuwe tabelnaam 'DimDate'
        aantal = pd.read_sql("SELECT COUNT(*) as count FROM DimDate", engine).iloc[0]['count']
        if aantal > 1000: 
            print("   DimDate was al netjes gevuld. Overslaan!")
            return 
    except Exception:
        pass

    print('   DimDate maken (inclusief Feestdagen API)...')
    
    belgische_feestdagen = set()
    for jaar in range(2016, 2031):
        try:
            url = f"https://date.nager.at/api/v3/PublicHolidays/{jaar}/BE"
            res = requests.get(url, timeout=5)
            if res.status_code == 200:
                for holiday in res.json():
                    belgische_feestdagen.add(holiday['date'])
        except Exception as e:
            print(f"     Kon feestdagen voor {jaar} niet ophalen: {e}")

    datums = pd.date_range(start="2016-01-01", end="2030-12-31")  
    df_date = pd.DataFrame({'fullDate_alternate_key' : datums})  

    df_date['DateKey'] = df_date['fullDate_alternate_key'].dt.strftime('%Y%m%d').astype(int)
    df_date['day_of_month'] = df_date['fullDate_alternate_key'].dt.day
    df_date['english_dayname_of_week'] = df_date['fullDate_alternate_key'].dt.day_name()

    dagen_nl = {'Monday': 'Maandag', 'Tuesday': 'Dinsdag', 'Wednesday': 'Woensdag', 
                'Thursday': 'Donderdag', 'Friday': 'Vrijdag', 'Saturday': 'Zaterdag', 'Sunday': 'Zondag'}
    df_date['dutch_dayname_of_week'] = df_date['english_dayname_of_week'].map(dagen_nl)
    
    df_date['day_of_week'] = df_date['fullDate_alternate_key'].dt.dayofweek + 1
    df_date['day_of_week_in_month'] = (df_date['day_of_month'] - 1) // 7 + 1
    df_date['day_of_week_in_year'] = df_date['fullDate_alternate_key'].dt.isocalendar().week
    df_date['day_of_quarter'] = df_date['fullDate_alternate_key'].dt.dayofyear - pd.PeriodIndex(df_date['fullDate_alternate_key'], freq='Q').start_time.dayofyear + 1
    df_date['day_of_year'] = df_date['fullDate_alternate_key'].dt.dayofyear
    df_date['week_of_month'] = df_date['day_of_week_in_month']
    df_date['week_of_quarter'] = (df_date['day_of_quarter'] - 1) // 7 + 1
    df_date['week_of_year'] = df_date['fullDate_alternate_key'].dt.isocalendar().week
    df_date['month'] = df_date['fullDate_alternate_key'].dt.month
    df_date['english_month_name'] = df_date['fullDate_alternate_key'].dt.month_name()
    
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

    df_date['is_holiday'] = df_date['fullDate_alternate_key'].apply(
        lambda x: 1 if (x.strftime('%Y-%m-%d') in belgische_feestdagen) or (x.dayofweek >= 5) else 0
    )

    # Opslaan in de nieuwe tabel 'DimDate'
    df_date.to_sql('DimDate', con=engine, if_exists='append', index=False)
    print("     DimDate succesvol opgevuld!")