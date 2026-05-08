import os
import sys
import argparse
from pyprojroot import here

from seed_time_date import check_and_seed_time_date
from etl_location import load_dim_location
from etl_bluebike import load_dim_bluebike, load_fact_bluebike
from etl_nmbs import load_dim_nmbs, load_fact_nmbs
from etl_countings import load_dim_counting_point, load_fact_countings
from etl_weather import load_dim_weatherstation, load_fact_meteo
from etl_transport import load_dim_transport
from etl_employee import load_dim_employee, load_fact_employee_travel
from etl_department import load_dim_department, load_fact_department
from etl_student import load_dim_student, load_fact_studentMobility


from db_config import get_engine
from util import log_message, print_banner, print_seperator, Color

# Paden
ROOT_DIR = here()
FILE_I_CSV_DIM_LOCATION =                                   ROOT_DIR / "data" / "DimLocation.csv"
FILE_I_CSV_DIM_BLUEBIKE_STATION =                           ROOT_DIR / "data" / "bluebike" / "DimBlueBikeStation.csv"
FILE_I_CSV_DIM_NMBS_STATION =                               ROOT_DIR / "data" / "nmbs" / "DimNMBSStation.csv"
FILE_I_CSV_TELPALEN_COMPLEET_V4 =                           ROOT_DIR / "data" / "telpalen" / "telpalen_compleet_v4.csv"
FILE_I_XLS_ZIPCODES_NUM_NL_2025 =                           ROOT_DIR / "data" / "zipcodes_num_nl_2025.xls"
FILE_I_TXT_UITSTOOT_IN_KG_CO2_PER_KM =                      ROOT_DIR / "data" / "uitstoot_in_kg_CO2_per_km"
FILE_I_CSV_FIETSVERGOEDINGEN_PERSONEEL_HOGENT_2024_2025 =   ROOT_DIR / "data" / "fietsvergoedingen_personeel_HOGENT_2024_2025.csv"
FILE_I_CSV_AANTALLEN_PER_ENTITEIT =                         ROOT_DIR / "data" / "Aantallen_per_Entiteit.csv"
FILE_I_CSV_FACT_BLUEBIKE_AVAILABILITY =                     ROOT_DIR / "data" / "bluebike" / "FactBlueBikeAvailability.csv"
FILE_I_CSV_FACT_NMBS_Arrivals =                             ROOT_DIR / "data" / "nmbs" / "FactNMBSArrivals.csv"
FILE_I_CSV_WEERDATA =                                       ROOT_DIR / "data" / "weerdata" / "weerdata.csv"
FILE_I_CSV_STATION =                                        ROOT_DIR / "data" / "station.csv"
FILE_I_XLSX_STUDENTEN =                                     ROOT_DIR / "data" / "vervoerStudenten.xlsx"

def stage_file_for_processing(filepath):
    """Hernoemt bestand om race conditions met scrapers te vermijden."""
    if not filepath.exists():
        return None
    processing_path = filepath.with_suffix(filepath.suffix + '.processing')
    if processing_path.exists():
        processing_path.unlink()
    os.rename(filepath, processing_path)
    return processing_path

def run_dwh_update():
    print_seperator("─", pos="top")
    engine = get_engine()
    log_message("DWH update gestart...", "TIJD")

    staged_bluebike = stage_file_for_processing(FILE_I_CSV_FACT_BLUEBIKE_AVAILABILITY)
    staged_nmbs = stage_file_for_processing(FILE_I_CSV_FACT_NMBS_Arrivals)
    staged_weer = stage_file_for_processing(FILE_I_CSV_WEERDATA)

    dim_tasks = [
        (check_and_seed_time_date,      [engine],                                                           "DimDate en DimTime Checken..."),
        (load_dim_location,             [FILE_I_CSV_DIM_LOCATION, engine],                                  "DimLocation Checken..."),
        (load_dim_bluebike,             [FILE_I_CSV_DIM_BLUEBIKE_STATION, engine],                          "DimBlueBikeStation Checken..."),
        (load_dim_nmbs,                 [FILE_I_CSV_DIM_NMBS_STATION, engine],                              "DimNMBSStation Checken..."),
        (load_dim_counting_point,       [FILE_I_CSV_TELPALEN_COMPLEET_V4, engine],                          "DimCountingPoint Checken..."),
        (load_dim_weatherstation,       [FILE_I_CSV_STATION, FILE_I_CSV_DIM_LOCATION, engine],              "DimWeatherStation Checken..."),
        (load_dim_transport,            [FILE_I_TXT_UITSTOOT_IN_KG_CO2_PER_KM, engine],                     "DimTransport Checken..."),
        (load_dim_department,           [FILE_I_CSV_AANTALLEN_PER_ENTITEIT, engine],                        "DimDepartment Checken..."),
        (load_dim_employee,             [FILE_I_CSV_FIETSVERGOEDINGEN_PERSONEEL_HOGENT_2024_2025, engine],  "DimEmployee Checken..."),
        (load_dim_student,              [FILE_I_XLSX_STUDENTEN, engine],                                    "DimStudent Checken...")
    ]

    fact_tasks = [
        (load_fact_bluebike,            [staged_bluebike, engine],                                          "FactBlueBikeAvailability Aanvullen..."),
        (load_fact_nmbs,                [staged_nmbs, engine],                                              "FactNMBSArrivals Aanvullen..."),
        (load_fact_countings,           [FILE_I_CSV_TELPALEN_COMPLEET_V4, engine],                          "FactCountings Aanvullen..."),
        (load_fact_meteo,               [staged_weer, engine],                                              "FactMeteo Aanvullen..."),
        (load_fact_employee_travel,     [FILE_I_CSV_FIETSVERGOEDINGEN_PERSONEEL_HOGENT_2024_2025, engine],  "FactEmployeeTravel Aanvullen..."),
        (load_fact_department,          [FILE_I_CSV_AANTALLEN_PER_ENTITEIT, engine],                        "FactDepartment Aanvullen..."),
        (load_fact_studentMobility,     [FILE_I_XLSX_STUDENTEN, engine],                                    "FactStudentMobility Aanvullen")
    ]

    # Dynamisch afbouwen
    fact_tasks_to_run = []
    for task in fact_tasks:
        func, args, msg = task
        # Controleer of het eerste argument (het bestand) None is
        if args[0] is None:
            log_message(f"Bestand ontbreekt, overgeslagen: {msg.replace(' Aanvullen...', '')}", "INFO")
        else:
            fact_tasks_to_run.append(task)

    def execute_tasks(tasks, section_name):
        if not tasks:
            return

        print_banner(section_name)
        total_tasks = len(tasks)
        log_message(f"{section_name.upper()} bijwerken...", type="VOORTGANG", current=0, max=total_tasks, newline_prepend=1, sep_top=True, sep_char="═")

        for i, (func, args, msg) in enumerate(tasks, 1):
            log_message(msg, "TIJD", newline_prepend=1)
            func(*args)

            if i != total_tasks:
                log_message(f"{section_name.upper()} bijwerken...", type="VOORTGANG", current=i, max=total_tasks, newline_prepend=1, sep_top=True, sep_char="═")
            else:
                log_message(f"{section_name.upper()} bijgewerkt", type="VOORTGANG", current=i, max=total_tasks, newline_prepend=1, sep_top=True, sep_bottom=True, sep_char="═")

    execute_tasks(dim_tasks, "dim")
    execute_tasks(fact_tasks_to_run, "fact")

    # Cleanup na succesvolle afronding
    files_to_clean = [staged_bluebike, staged_nmbs, staged_weer]
    for f in files_to_clean:
        if f and f.exists():
            f.unlink()
            log_message(f"Opgeschoond: {f.name}", "INFO")

    log_message("DWH update voltooid", "TIJD")
    print_seperator("─", pos="bottom")

import datetime
import re


class _TeeLogger:
    """Stream wrapper die naar terminal én log-file schrijft.

    De ANSI escape codes worden uit de file-output gestript zodat de
    log leesbaar blijft buiten een terminal.
    """

    _ANSI = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')

    def __init__(self, terminal, log_file):
        self.terminal = terminal
        self.log_file = log_file

    def write(self, obj):
        if self.terminal:
            self.terminal.write(obj)
            self.terminal.flush()
        if self.log_file:
            self.log_file.write(self._ANSI.sub('', obj))
            self.log_file.flush()

    def flush(self):
        if self.terminal:
            self.terminal.flush()
        if self.log_file:
            self.log_file.flush()

    def __getattr__(self, attr):
        if self.terminal:
            return getattr(self.terminal, attr)
        return getattr(self.log_file, attr)


def _setup_etl_logging(quiet: bool = False, keep_latest: int = 5):
    """Maak log file + tee stdout/stderr.

    Returns (log_file_path, restore_callable). Caller moet `restore` aanroepen
    na afloop om sys.stdout/stderr te herstellen en de file te sluiten.
    """
    log_dir = ROOT_DIR / "logs" / "etl"
    log_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.datetime.now().strftime("%d-%m-%Y_%H-%M-%S")
    log_file_path = log_dir / f"main_{timestamp}.log"
    log_file = open(log_file_path, 'w', encoding='utf-8')

    saved_stdout, saved_stderr = sys.stdout, sys.stderr
    terminal_out = None if quiet else saved_stdout
    terminal_err = None if quiet else saved_stderr

    sys.stdout = _TeeLogger(terminal_out, log_file)
    sys.stderr = _TeeLogger(terminal_err, log_file)

    # Prune: hou enkel de meest recente N logs
    for old in sorted(
        log_dir.glob("main_*.log"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )[keep_latest:]:
        try:
            old.unlink()
        except OSError:
            pass

    def restore():
        try:
            sys.stdout = saved_stdout
            sys.stderr = saved_stderr
        finally:
            try:
                log_file.close()
            except Exception:
                pass

    return log_file_path, restore


def run_dwh_update_with_logs(quiet: bool = False) -> str:
    """Public entry: setup logging + run ETL + cleanup. Returns log path."""
    log_path, restore = _setup_etl_logging(quiet=quiet)
    try:
        print_banner("ETL", color=Color.YELLOW, bordered=False)
        run_dwh_update()
    finally:
        restore()
    return str(log_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-q", "--quiet", action="store_true")
    args = parser.parse_args()
    run_dwh_update_with_logs(quiet=args.quiet)
