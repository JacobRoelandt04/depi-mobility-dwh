import pytest
from conftest import run_check, run_custom_check, run_tolerance_check
from validation_utils import table

# Pas aan naar jouw database structuur
TABLE = 'DimCountingPoint'
COLUMNS = {
    "counting_point_key": "Counting_point_key",
    "counting_point_name": "counting_point_name",
    "location_key": "LocationKey",      # Toegevoegd voor de Foreign Key check
    "latitude": "Latitude",
    "longitude": "Longitude"    
}

check = table(TABLE)

CHECKS = [
    check("row_count", 356),
    # Omdat province nu in DimLocation zit, controleren we of de koppeling (FK) bestaat
    check("not_null", COLUMNS['location_key']),
    check("unique", COLUMNS["counting_point_key"]),
]


@pytest.mark.parametrize("check_def", CHECKS, ids=[c["name"] for c in CHECKS])
def test_countingpoints_locaties(db, check_def):
    run_check(db, check_def)


@pytest.mark.parametrize(
    "province, expected_count",
    [
        ("Antwerpen", 105),
        ("West-Vlaanderen", 53),
        ("Oost-Vlaanderen", 53),
        ("Vlaams-Brabant", 67),
        ("Limburg", 77),        
    ],
    ids=lambda x: str(x),
)
def test_countingpoints_locations_count_per_province(db, province, expected_count):
    # AANGEPAST: We doen een JOIN met DimLocation om op dl.Province te filteren
    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE} dc
        JOIN DimLocation dl ON dc.LocationKey = dl.LocationKey
        WHERE dl.Province = ?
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
    "MainMunicipality, expected_count",
    [
        ("%Wervik%", 2),
        ("%Ieper%", 3),
        ("%Lokeren%", 3),  
        ("%Lanaken%", 2),  
        ("%Sint-Martens-Latem%",0),         
        ("Mechelen",7),                  
    ],
    ids=lambda x: str(x),
)
def test_countingpoint_locations_count_in_municipality(db, MainMunicipality, expected_count):
    # AANGEPAST: We doen een JOIN met DimLocation om op dl.Municipality te filteren
    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE} dc
        JOIN DimLocation dl ON dc.LocationKey = dl.LocationKey
        WHERE dl.MainMunicipality LIKE ?
    """

    run_custom_check(
        db=db,
        table=TABLE,
        name=f"aantal records voor telpalen in {MainMunicipality}",
        sql=sql,
        expected=expected_count,
        params=(MainMunicipality,), # Tip: vergeet de komma niet, params verwacht een tuple!
    )