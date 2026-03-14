# BELANGRIJK
# Dit script hoort maar 1 keer uitgevoerd te worden bij creatie van de DWH, daarna nooit meer
# Het staat wel in de main.py, maar dat is veilig want het checkt eerst of DimDate en DimTime al gevuld zijn
import pandas as pd
from datetime import datetime, timedelta
from sqlalchemy import text
from db_config import get_engine
import calendar

engine = get_engine()

def seed_dim_time():
    print("Start met genereren van 86.400 seconden voor DimTime...")
    times = []
    
    for h in range(24):
        for m in range(60):
            for s in range(60):
                time_key = int(f"{h:02d}{m:02d}{s:02d}")
                full_time = f"{h:02d}:{m:02d}:{s:02d}"
                am_pm = 'AM' if h < 12 else 'PM'
                hour12 = h if 0 < h <= 12 else (12 if h == 0 else h - 12)
                
                times.append({
                    'time_key': time_key,
                    'fullTime': full_time,
                    'hour': h,
                    'minute': m,
                    'AM_PM': am_pm,
                    'hour12': hour12
                })
                
    df_time = pd.DataFrame(times)
    
    with engine.begin() as conn:
        print("Wegschrijven naar database (dit duurt een paar seconden)...")
        df_time.to_sql('DimTime', conn, if_exists='append', index=False, chunksize=10000)
    print("DimTime is succesvol gevuld!")

def seed_dim_date(start_year=2015, end_year=2030):
    print(f"Start met genereren van datums tussen {start_year} en {end_year} voor DimDate...")
    dates = []
    
    start_date = datetime(start_year, 1, 1)
    end_date = datetime(end_year, 12, 31)
    delta = timedelta(days=1)
    
    dutch_days = {0: 'Maandag', 1: 'Dinsdag', 2: 'Woensdag', 3: 'Donderdag', 4: 'Vrijdag', 5: 'Zaterdag', 6: 'Zondag'}
    dutch_months = {1: 'Januari', 2: 'Februari', 3: 'Maart', 4: 'April', 5: 'Mei', 6: 'Juni', 7: 'Juli', 8: 'Augustus', 9: 'September', 10: 'Oktober', 11: 'November', 12: 'December'}

    current_date = start_date
    while current_date <= end_date:
        date_key = int(current_date.strftime('%Y%m%d'))
        
        dates.append({
            'DateKey': date_key,
            'fullDate_alternate_key': current_date.date(),
            'day_of_month': current_date.day,
            'english_dayname_of_week': calendar.day_name[current_date.weekday()],
            'dutch_dayname_of_week': dutch_days[current_date.weekday()],
            'day_of_week': current_date.weekday() + 1,
            'day_of_week_in_month': (current_date.day - 1) // 7 + 1,
            'day_of_week_in_year': int(current_date.strftime('%W')) + 1,
            'day_of_quarter': (current_date - datetime(current_date.year, 3 * ((current_date.month - 1) // 3) + 1, 1)).days + 1,
            'day_of_year': current_date.timetuple().tm_yday,
            'week_of_month': (current_date.day - 1) // 7 + 1,
            'week_of_quarter': ((current_date - datetime(current_date.year, 3 * ((current_date.month - 1) // 3) + 1, 1)).days // 7) + 1,
            'week_of_year': int(current_date.strftime('%V')),
            'month': current_date.month,
            'english_month_name': calendar.month_name[current_date.month],
            'dutch_month_name': dutch_months[current_date.month],
            'month_of_quarter': (current_date.month - 1) % 3 + 1,
            'quarter': (current_date.month - 1) // 3 + 1,
            'quarter_name': f"Q{(current_date.month - 1) // 3 + 1}",
            'Year': current_date.year,
            'month_year': current_date.strftime('%m-%Y'),
            'MMYYYY': current_date.strftime('%m%Y'),
            'is_holiday': 0 
        })
        current_date += delta

    df_date = pd.DataFrame(dates)
    
    with engine.begin() as conn:
        print("Wegschrijven naar database...")
        df_date.to_sql('DimDate', conn, if_exists='append', index=False, chunksize=1000)
    print("DimDate is succesvol gevuld!")

def check_and_seed_time_date(start_year=2015, end_year=2030):
    """Controleert of DimTime en DimDate leeg zijn. Zo ja, vul ze automatisch in."""
    
    with engine.connect() as conn:
        time_count = conn.execute(text("SELECT COUNT(*) FROM DimTime")).scalar()
        if time_count == 0:
            print("DimTime is leeg. Generatie wordt gestart...")
            seed_dim_time()
            
        date_count = conn.execute(text("SELECT COUNT(*) FROM DimDate")).scalar()
        if date_count == 0:
            print("DimDate is leeg. Generatie wordt gestart...")
            seed_dim_date(start_year, end_year)

if __name__ == "__main__":
    check_and_seed_time_date()