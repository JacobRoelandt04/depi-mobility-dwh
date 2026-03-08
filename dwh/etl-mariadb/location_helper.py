import csv
import mysql.connector

class Color:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'

CSV_LOCATION_FILE = "../data/zipcodes_num_nl_2025.csv"

def get_location_keys(zipcodes, cursor, csv_path=CSV_LOCATION_FILE):
    """
    Krijgt een lijst/set van zipcodes (strings).
    Geeft een dictionary terug: { 'zipcode': LocationKey }
    Nieuwe zipcodes worden automatisch (JIT) opgezocht in de CSV en in DimLocation gestoken.
    """
    if not zipcodes:
        return {}

    # Zorg dat we met unieke strings werken
    unique_zipcodes = list(set([str(z).strip() for z in zipcodes if z]))
    if not unique_zipcodes:
        return {}

    # 1. Check welke postcodes al in de database (DimLocation) zitten
    format_strings = ','.join(['%s'] * len(unique_zipcodes))
    query_select = f"SELECT Zipcode, LocationKey FROM DimLocation WHERE Zipcode IN ({format_strings})"
    
    cursor.execute(query_select, tuple(unique_zipcodes))
    existing_locations = {str(row[0]): row[1] for row in cursor.fetchall()}

    # 2. Bepaal welke postcodes nog ontbreken
    missing_zipcodes = set(unique_zipcodes) - set(existing_locations.keys())

    # 3. Als er niks ontbreekt, return dan meteen de bestaande keys
    if not missing_zipcodes:
        return existing_locations

    print(f"{Color.YELLOW}[INFO]{Color.RESET} {len(missing_zipcodes)} nieuwe postcodes gevonden. CSV raadplegen...")

    # 4. Zoek de ontbrekende postcodes op in de CSV
    new_locations_data = {}
    try:
        with open(csv_path, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                postcode = str(row['Postcode']).strip()
                if postcode in missing_zipcodes:
                    # Als de postcode nog niet is opgeslagen, OF we vinden de hoofdgemeente (Deelgemeente == 'Neen')
                    # overschrijven we eerdere, mogelijk minder relevante deelgemeenten van dezelfde postcode.
                    is_hoofdgemeente = row.get('Deelgemeente', '').strip().lower() == 'neen'
                    
                    if postcode not in new_locations_data or is_hoofdgemeente:
                        new_locations_data[postcode] = (
                            postcode,
                            row.get('Provincie', '') or None,
                            row.get('Hoofdgemeente', '') or None,
                            row.get('Plaatsnaam', '') or None
                        )
    except Exception as e:
        print(f"{Color.RED}[FOUT]{Color.RESET} Fout bij lezen van locatie CSV: {e}")

    # 5. Insert de nieuwe postcodes in de database
    if new_locations_data:
        query_insert = """
            INSERT INTO DimLocation (Zipcode, Province, MainMunicipality, Municipality) 
            VALUES (%s, %s, %s, %s)
        """
        data_to_insert = list(new_locations_data.values())
        try:
            cursor.executemany(query_insert, data_to_insert)
            print(f"{Color.GREEN}[SUCCES]{Color.RESET} {cursor.rowcount} nieuwe locaties toegevoegd aan DimLocation.")
            
            # Haal de nieuw gegenereerde LocationKeys direct weer op
            new_zipcodes_list = list(new_locations_data.keys())
            format_strings_new = ','.join(['%s'] * len(new_zipcodes_list))
            query_select_new = f"SELECT Zipcode, LocationKey FROM DimLocation WHERE Zipcode IN ({format_strings_new})"
            cursor.execute(query_select_new, tuple(new_zipcodes_list))
            
            for row in cursor.fetchall():
                existing_locations[str(row[0])] = row[1]

        except Exception as e:
            print(f"{Color.RED}[FOUT]{Color.RESET} Fout bij wegschrijven naar DimLocation: {e}")

    # 6. Geef de complete mapping terug
    return existing_locations