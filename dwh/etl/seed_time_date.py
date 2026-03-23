import pandas as pd
import requests
from util import log_message

def fill_DimTime(engine):
    """Vult de DimTime tabel voor elke minuut van de dag"""
    try:
        # 1. Check of de tabel al data bevat. iloc[0]['count'] pakt het eerste getal uit het resultaat.
        aantal = pd.read_sql("SELECT COUNT(*) as count FROM DimTime", engine).iloc[0]['count']
        if aantal >= 1440:
            log_message("DimTime al gevuld", "INFO", tabs=1)
            return # Stop de functie als er al data is (voorkomt dubbels)
    except Exception as e:
        log_message(f"Kon DimTime niet checken: {e}", "FOUT", tabs=1)

    log_message("DimTime genereren...", "INFO", tabs=1)
    
    # 2. pd.date_range maakt een lijst van tijden. 
    # freq="s" betekent dat we elke seconde genereren (voor een zeer gedetailleerde klok).
    tijden = pd.date_range("00:00:00", "23:59:59", freq="s")
    
    # 3. We maken een DataFrame waarbij we de tijden splitsen in bruikbare kolommen.
    df_time = pd.DataFrame({
        # strftime('%H%M%S') maakt van "14:30:05" het getal 143005 (onze sleutel)
        'time_key': tijden.strftime('%H%M%S').astype(int), 
        'fullTime': tijden.strftime('%H:%M:%S'), 
        'hour': tijden.hour,
        'minute': tijden.minute,
        'second': tijden.second,
        'AM_PM': tijden.strftime('%p'), # Geeft aan of het ochtend (AM) of middag (PM) is
        'hour12' : tijden.strftime('%I').astype(int) # 12-uurs klok (handig voor rapporten)
    })

    log_message("Aantal entries", "RESULTAAT", result=len(df_time),tabs=1)
    log_message("Schrijven naar DimTime...", "INFO", tabs=1)
    # index=False zorgt dat we de rijnummers van pandas niet opslaan in SQL
    df_time.to_sql('DimTime', con=engine, if_exists='append', index=False)
    log_message("DimTime opgevuld", "SUCCES", newline_append=1, tabs=1)

def fill_DimDate(engine):
    """Vult de DimDate tabel volledig zonder NULL-waarden door alle kolommen te berekenen"""
    # 1. Controleer of de tabel al gevuld is (we willen geen 15 jaar aan datums dubbel inladen)
    try:
        aantal = pd.read_sql("SELECT COUNT(*) as count FROM DimDate", engine).iloc[0]['count']
        if aantal > 1000: 
            log_message("DimDate al gevuld", "INFO", tabs=1)
            return 
    except:
        pass

    # 2. API Call: We halen voor elk jaar (2016-2030) de officiële Belgische feestdagen op.
    # Dit is 'Data Verrijking' van een externe bron.
    log_message("Belgische feestdagen ophalen...", "INFO",tabs=1)
    belgische_feestdagen = set() # Een set() slaat alleen unieke waarden op
    for jaar in range(2016, 2031):
        try:
            # requests.get maakt verbinding met de online feestdagen-database
            res = requests.get(f"https://date.nager.at/api/v3/PublicHolidays/{jaar}/BE", timeout=5)
            if res.status_code == 200:
                for holiday in res.json(): 
                    belgische_feestdagen.add(holiday['date'])
        except: 
            continue # Als internet even wegvalt, gaat hij gewoon door naar het volgende jaar

    # 3. Datums genereren. We maken een kalender van 2015 tot en met 2030.
    log_message("Dimtime genereren...", "INFO", tabs=1)
    datums = pd.date_range(start="2015-01-01", end="2030-12-31")
    df_date = pd.DataFrame({'fullDate_alternate_key': datums})

    # 4. Kolommen berekenen (Feature Engineering)
    # .dt is de 'accessor' van pandas om datum-informatie op te vragen
    df_date['DateKey'] = df_date['fullDate_alternate_key'].dt.strftime('%Y%m%d').astype(int) # Bv: 20250322
    df_date['day_of_month'] = df_date['fullDate_alternate_key'].dt.day
    df_date['english_dayname_of_week'] = df_date['fullDate_alternate_key'].dt.day_name()
    
    # Vertaling: We mappen de Engelse namen naar het Nederlands met een dictionary {}
    dagen_nl = {'Monday': 'maandag', 'Tuesday': 'dinsdag', 'Wednesday': 'woensdag', 'Thursday': 'donderdag', 'Friday': 'vrijdag', 'Saturday': 'zaterdag', 'Sunday': 'zondag'}
    df_date['dutch_dayname_of_week'] = df_date['english_dayname_of_week'].map(dagen_nl)
    
    # ISO-standaard: Maandag is 1, Zondag is 7 (+1 omdat pandas bij 0 begint)
    df_date['day_of_week'] = df_date['fullDate_alternate_key'].dt.dayofweek + 1
    
    # Berekening voor dag/week in kwartaal
    def get_day_of_quarter(d):
        # Zoek de startdatum van het huidige kwartaal
        quarter_start = pd.Timestamp(year=d.year, month=((d.month - 1) // 3) * 3 + 1, day=1)
        return (d - quarter_start).days + 1
    
    df_date['day_of_quarter'] = df_date['fullDate_alternate_key'].apply(get_day_of_quarter)
    
    # 5. Is het vakantie?
    # We gebruiken een lambda-functie: Het is 1 (True) als het een feestdag is OF weekend (dayofweek >= 5)
    df_date['is_holiday'] = df_date['fullDate_alternate_key'].apply(
        lambda x: 1 if (x.strftime('%Y-%m-%d') in belgische_feestdagen) or (x.dayofweek >= 5) else 0
    )

    log_message("Aantal entries", "RESULTAAT", result=len(df_date),tabs=1)
    log_message("Schrijven naar DimDate...", "INFO", tabs=1)
    # Schrijf de volledige kalender naar SQL
    df_date.to_sql('DimDate', con=engine, if_exists='append', index=False)
    log_message("DimDate opgevuld", "SUCCES", tabs=1)

def check_and_seed_time_date(engine):
    """Hoofdfunctie die wordt aangeroepen vanuit main.py"""
    fill_DimTime(engine)
    fill_DimDate(engine)