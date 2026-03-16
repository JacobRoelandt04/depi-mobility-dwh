import pytest
from conftest import run_check, run_custom_check
from validation_utils import table

TABLE = 'DimTime'
COLUMNS = {
    "time_key": "time_key",
    "hour": "hour",
    "minute": "minute",
    "second": "second"
}

check = table(TABLE)

CHECKS = [
    check("row_count", 86400),
    check("not_null", COLUMNS['time_key']),
    check("unique", COLUMNS['time_key']),
]

@pytest.mark.parametrize("check_def", CHECKS, ids=[c["name"] for c in CHECKS])
def test_DimTime(db, check_def):
    run_check(db, check_def)


@pytest.mark.parametrize(
    "time_key, hour, minute, second",
    [
        (12, 0, 0, 12),
        (15730, 1, 57, 30),
        (32405, 3, 24, 5),
        (64159, 6, 41, 59),
        (111000, 11, 10, 0),
        (150315, 15, 3, 15),                     
        (163742, 16, 37, 42),                      
    ]
)
def test_time_attributes(db, time_key, hour, minute, second):

    sql = f"""
        SELECT COUNT(*)
        FROM {TABLE}
        WHERE {COLUMNS['time_key']} = ?
        AND {COLUMNS['hour']} = ?
        AND {COLUMNS['minute']} = ? 
        AND {COLUMNS['second']} = ?
    """

    run_custom_check(
        db=db,
        table=TABLE,
        name=f"controle tijd {time_key}",
        sql=sql,
        expected=1,
        params=(time_key, hour, minute, second),
    )