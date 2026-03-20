import pytest
from conftest import run_check, run_custom_check, run_tolerance_check
from validation_utils import table

# Pas aan
TABLE = 'DimBlueBikeStation'
COLUMNS = {
    "bluebikelocation_key": "bluebikelocation_key",
    "id": "id",
    "name": "Name",
    "location_key": "LocationKey",
    "latitude": "Latitude",
    "longitude": "Longitude"
}

check = table(TABLE)

CHECKS = [
    check("row_count", 254),        # er zijn intussen stations bijgekomen: stond op 252
    check("not_null", COLUMNS['name']),
    check("no_empty", COLUMNS['name']),
    check("unique_key", [COLUMNS["latitude"], COLUMNS["longitude"]]),
    check("unique", COLUMNS["name"]),
]


@pytest.mark.parametrize("check_def", CHECKS, ids=[c["name"] for c in CHECKS])
def test_blue_bike_locaties(db, check_def):
    run_check(db, check_def)

@pytest.mark.parametrize(
    "province, expected_count",
    [
        ("Antwerpen", 40),
        ("Oost-Vlaanderen", 87),
        ("West-Vlaanderen", 21),
        ("Limburg", 21),
        ("Vlaams-Brabant", 74),
        ("Luik", 1),
        ("Henegouwen", 1),        
    ],
    ids=lambda x: str(x),
)

def test_blue_bike_locations_count_per_province(db, province, expected_count):
    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE} b
        INNER JOIN DimLocation loc ON b.{COLUMNS['location_key']} = loc.LocationKey
        WHERE loc.province = ?
    """

    run_tolerance_check(
        db=db,
        table=TABLE,
        name=f"aantal records voor provincie {province}",
        sql=sql,
        expected=expected_count,
        tolerance=2,
        params=(province,),
    )

@pytest.mark.parametrize(
    "zipcode, expected_count",
    [
        # resultaten aangepast van 3 naar 4 omdat er waarschijnlijk een station is bijgekomen.
        # Dit zijn alle bb stations op postcode 9000:
        # Gent-Sint-Pieters Station St-Denijs, Gent-Sint-Pieters Station Hendrika, Gent-Dampoort Station, Evergem Gentweg
        (9000, 4), 
        (9051, 1),
        (9800, 2),
        (8500, 2),       
    ],
    ids=lambda x: str(x),
)

def test_blue_bike_locations_count_in_zipcode(db, zipcode, expected_count):
    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE} b
        INNER JOIN DimLocation loc ON b.{COLUMNS['location_key']} = loc.LocationKey
        WHERE loc.zipcode = ?
    """

    run_custom_check(
        db=db,
        table=TABLE,
        name=f"aantal records voor zipcode {zipcode}",
        sql=sql,
        expected=expected_count,
        params=(zipcode,),
    )

@pytest.mark.parametrize(
    "word, expected_count",
    [
        ('%station%', 131)
    ],
    ids=lambda x: str(x),
)

def test_blue_bike_locations_count_name_contains_station(db, word, expected_count):
    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE}
        WHERE {COLUMNS['name']} LIKE ?
    """

    run_custom_check(
        db=db,
        table=TABLE,
        name=f"aantal records voor word {word}",
        sql=sql,
        expected=expected_count,
        params=(word,),
    )
