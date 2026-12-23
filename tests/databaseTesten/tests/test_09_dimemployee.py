import pytest
from conftest import run_check, run_custom_check
from validation_utils import table

# Pas aan
TABLE = 'DimEmployee'
COLUMNS = {
    "employee_key": "EmployeeKey",
    "employee_id": "EmployeeID",
    "department_name": "Faculty/Departement",
    "location_key": "LocationKey",
}

check = table(TABLE)

CHECKS = [
    check("not_null", COLUMNS['employee_key']),
    check("unique", COLUMNS['employee_key']),
]

@pytest.mark.parametrize("check_def", CHECKS, ids=[c["name"] for c in CHECKS])
def test_DimEmployee(db, check_def):
    run_check(db, check_def)


# Fictieve voorbeeldwaarden: vervang door records uit de eigen brondata
@pytest.mark.parametrize(
    "employee_id, department_name, zipcode, province",
    [
        (1, 'AFD-A', 9000, 'Oost-Vlaanderen'),
        (2, 'AFD-B', 2000, 'Antwerpen'),
        (3, 'AFD-C', 8000, 'West-Vlaanderen'),
        (4, 'AFD-D', 3000, 'Vlaams-Brabant'),
        (5, 'AFD-E', 3500, 'Limburg'),
        (6, 'AFD-F', 9300, 'Oost-Vlaanderen'),
    ]
)
def test_employees_attributes(db, employee_id, department_name, zipcode, province ):
    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE} e
        INNER JOIN DimLocation loc ON e.{COLUMNS['location_key']} = loc.LocationKey
        JOIN DimDepartment d ON d.DepartmentKey = e.DepartementKey
        WHERE e.{COLUMNS['employee_id']} = ?
        AND d.DepartmentName = ?
        AND loc.zipcode = ?
        AND loc.province = ?
    """

    run_custom_check(
        db=db,
        table=TABLE,
        name=f"controle personeelslid {employee_id}",
        sql=sql,
        expected=1,
        params=(employee_id, department_name, zipcode, province),
    )
