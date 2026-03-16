import pytest
from conftest import run_check, run_custom_check
from validation_utils import table

# Pas aan
TABLE = 'DimWeatherStation'
COLUMNS = {
    "weatherstation_key": "WeatherStationKey",
    "weatherstation_name": "Name",
    "location_key": "LocationKey",
    "latitude": "Latitude",
    "longitude": "Longitude"    
}

check = table(TABLE)

CHECKS = [
    check("row_count", 14),
    check("not_null", COLUMNS['weatherstation_name']),
    check("no_empty", COLUMNS['weatherstation_name']),
    check("unique_key", [COLUMNS["latitude"], COLUMNS["longitude"]]),
    check("unique", COLUMNS["weatherstation_name"]),
]


@pytest.mark.parametrize("check_def", CHECKS, ids=[c["name"] for c in CHECKS])
def test_weatherstations_locaties(db, check_def):
    run_check(db, check_def)

@pytest.mark.parametrize(
    "province, expected_count",
    [
        ("Antwerpen", 3),
        ("Limburg", 1),
        ("West-Vlaanderen", 3),
        ("Oost-Vlaanderen", 1),
        ("Luxemburg", 2),
        ("Luik", 1),
        ("Namen", 2),        
    ],
    ids=lambda x: str(x),
)

def test_weatherstations_locations_count_per_province(db, province, expected_count):
    # aangepaste query voor onze db architectuur
    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE} ws
        JOIN DimLocation loc 
            ON ws.{COLUMNS['location_key']} = loc.LocationKey
        WHERE loc.province = ?
    """

    run_custom_check(
        db=db,
        table=TABLE,
        name=f"aantal records voor provincie {province}",
        sql=sql,
        expected=expected_count,
        params=(province,),
    )

@pytest.mark.parametrize(
    "weatherstation_name, zipcode, expected_count",
    [
        ("Beitem", 8800, 1),
        ("Retie", 2470, 1),
        ("Uccle", 1180, 1),  
        ("Buzenol", 6760, 1),  
        ("Mont Rigi", 4950, 1),                
    ],
    ids=lambda x: str(x),
)

def test_blue_bike_locations_count_in_zipcode(db, weatherstation_name, zipcode, expected_count):
    # aangepaste query
    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE} ws
        JOIN DimLocation loc 
            ON ws.{COLUMNS['location_key']} = loc.LocationKey
        WHERE ws.{COLUMNS['weatherstation_name']} = ? 
          AND loc.zipcode = ?
    """

    run_custom_check(
        db=db,
        table=TABLE,
        name=f"aantal records voor weatherstation {weatherstation_name} en zipcode {zipcode}",
        sql=sql,
        expected=expected_count,
        params=(weatherstation_name,zipcode),
    )

