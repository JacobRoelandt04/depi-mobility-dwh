from datetime import datetime, timezone
import requests
import json
import os
import pandas as pd
import time
from datetime import datetime, timezone
from dateutil.relativedelta import relativedelta

COUNTRY = 'BE'
START_TIME =  time.time()
OUTPUT_FILE_STATIONS = f'../data/openaq_locaties{START_TIME}.json'
OUTPUT_FILE_DATA = f'../data/openaq_data{START_TIME}.csv'
API_KEY = 'REMOVED'

def scrape_openaq_stations():
    url = "https://api.openaq.org/v3/locations"

    params = {'limit': 1000,'iso': COUNTRY}
    headers = {'X-API-Key': API_KEY,'Content-Type': 'application/json'}

    try:
        response = requests.get(url, headers=headers, params=params)

        response.raise_for_status()
        os.makedirs(os.path.dirname(OUTPUT_FILE_STATIONS), exist_ok=True)

        with open(OUTPUT_FILE_STATIONS, 'w', encoding='utf-8') as f:
            json.dump(response.json(), f, indent=4)


    except requests.exceptions.RequestException as e:
        print(f"Er is een fout opgetreden: {e}")
        if response.status_code == 401:
            print("Check je API key: de server gaf 'Invalid credentials'.")

def scrape_opensq_data_van_stations():
    with open(OUTPUT_FILE_STATIONS, 'r') as f:
        data = json.load(f)
    df = pd.json_normalize(data['results'])

    df = df[['id', 'sensors']]
    df = df.explode('sensors')
    df['sensor_id'] = df['sensors'].apply(lambda x: x['id'] if isinstance(x, dict) else None)
    df = df[['id', 'sensor_id']]

    sensor_data = pd.DataFrame()

    for s_id in df['sensor_id'].unique():
        headers = {"X-API-Key": API_KEY, "Content-Type": "application/json"}
        url = f"https://api.openaq.org/v3/sensors/{s_id}/hours"
        endpoint_results = []

        start = datetime(2026, 4, 1, tzinfo=timezone.utc)
        end = datetime.now(timezone.utc)
        current = start

        while current < end:
            next_month = min(current + relativedelta(months=1), end)
            params = {
                "datetime_from": current.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "datetime_to": next_month.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "limit": 1000
            }

            try:
                response = requests.get(url, headers=headers, params=params)
                response.raise_for_status()
                data = response.json()

                if data['results']:
                    df_page = pd.json_normalize(data['results'])
                    df_page['sensor_id'] = s_id
                    endpoint_results.append(df_page)
                    print(f"Data voor sensor {s_id} voor {current.strftime('%Y-%m')} succcesvol")
                else:
                    print(f"Geen data voor sensor {s_id} voor {current.strftime('%Y-%m')}")

            except requests.exceptions.RequestException as e:
                print(f"Fout: {e}")

            current = next_month

        if endpoint_results:
            sensor_data = pd.concat([sensor_data, *endpoint_results], ignore_index=True)

    sensor_data.to_csv(f"{OUTPUT_FILE_DATA}", index=False)

if __name__ == "__main__":
    scrape_openaq_stations()
    scrape_opensq_data_van_stations()
