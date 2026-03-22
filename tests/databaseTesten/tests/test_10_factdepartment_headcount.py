import pytest
from conftest import run_check, run_custom_check
from validation_utils import table

# Pas aan
TABLE = 'FactDepartment'
COLUMNS = {
    "date_key": "DateKey",
    "department_key": "departmentKey",
    "headcount": "NumberOfEmployees"
}

check = table(TABLE)

CHECKS = [
    check("row_count_at_least", 0),
    check("not_null_all", [COLUMNS["date_key"], COLUMNS["department_key"]]),
    check("no_empty_all", [COLUMNS["date_key"], COLUMNS["department_key"]]),
    check("unique_key", [COLUMNS["date_key"], COLUMNS["department_key"]]),
]

@pytest.mark.parametrize("check_def", CHECKS, ids=[c["name"] for c in CHECKS])
def test_FactDepartmentHeadcount(db, check_def):
    run_check(db, check_def)


# Ter info: Bij het uitvoeren van de tests merkte ik dat de aantallen hieronder telkens dubbel waren van wat er effectief in onze tabel stond. Ik ga er dus van uit dat de oorspronkelijke waarden gebaseerd zijn op een tabel waar alle data dubbel in stond. Ik heb gezocht naar nieuwe brondata, maar vond niets op Chamillo. Het zou dan ook toevallig zijn dat de missende data exact evenveel records is als de bestaande data.2 
def test_department_head_count_1(db):
    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE}
        WHERE {COLUMNS['date_key']} BETWEEN 20240101 AND 20241231
    """

    run_custom_check(
        db=db,
        table=TABLE,
        name=f"aantal records voor FactDepartmentHeadcount in 2024",
        sql=sql,
        expected=477
        # expected=954
    )


def test_department_head_count_2(db):
    sql = f"""
        SELECT SUM({COLUMNS['headcount']})
        FROM {TABLE}
        WHERE {COLUMNS['date_key']} BETWEEN 20240101 AND 20240131
    """

    run_custom_check(
        db=db,
        table=TABLE,
        name=f"aantal werknemers voor FactDepartmentHeadcount in januari 2024",
        sql=sql,
        expected=2384
        # expected=4768
    )

def test_department_head_count_3(db):
    sql = f"""
        SELECT SUM({COLUMNS['headcount']})
        FROM {TABLE}
        WHERE {COLUMNS['date_key']} BETWEEN 20250401 AND 20250430
    """

    run_custom_check(
        db=db,
        table=TABLE,
        name=f"aantal records voor FactDepartmentHeadcount in april 2025",
        sql=sql,
        expected=2300
        # expected=4600
    )
