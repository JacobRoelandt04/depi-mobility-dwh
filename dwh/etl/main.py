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

from db_config import get_engine
from util import log_message, print_banner, print_seperator, Color

#Paden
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

def run_dwh_update():
    print_seperator("─", pos="top")
    engine = get_engine()
    log_message("DWH update gestart...", "TIJD")

    # (Functie, [Argumenten], Log_Bericht)
    dim_tasks = [
        (check_and_seed_time_date,  [engine],                                                                               "DimDate en DimTime Checken..."),
        (load_dim_location,         [FILE_I_CSV_DIM_LOCATION, engine],                                                      "DimLocation Checken..."),
        (load_dim_bluebike,         [FILE_I_CSV_DIM_BLUEBIKE_STATION, engine],                                              "DimBlueBikeStation Checken..."),
        (load_dim_nmbs,             [FILE_I_CSV_DIM_NMBS_STATION, engine],                                                  "DimNMBSStation Checken..."),
        (load_dim_counting_point,   [FILE_I_CSV_TELPALEN_COMPLEET_V4, engine],                                              "DimCountingPoint Checken..."),
        (load_dim_weatherstation,   [FILE_I_CSV_STATION, FILE_I_XLS_ZIPCODES_NUM_NL_2025, FILE_I_CSV_DIM_LOCATION, engine], "DimWeatherStation Checken..."),
        (load_dim_transport,        [FILE_I_TXT_UITSTOOT_IN_KG_CO2_PER_KM, engine],                                         "DimTransport Checken..."),
        (load_dim_department,      [FILE_I_CSV_AANTALLEN_PER_ENTITEIT, engine],                                             "DimDepartment Checken..."),
        (load_dim_employee,         [FILE_I_CSV_FIETSVERGOEDINGEN_PERSONEEL_HOGENT_2024_2025, engine],                      "DimEmployee Checken...")
        # TODO
        # DimStudent
    ]

    fact_tasks = [
        (load_fact_bluebike,    [FILE_I_CSV_FACT_BLUEBIKE_AVAILABILITY, engine],                    "FactBlueBikeAvailability Aanvullen..."),
        (load_fact_nmbs,        [FILE_I_CSV_FACT_NMBS_Arrivals, engine],                            "FactNMBSArrivals Aanvullen..."),
        (load_fact_countings,   [FILE_I_CSV_TELPALEN_COMPLEET_V4, engine],                          "FactCountings Aanvullen..."),
        (load_fact_meteo,       [FILE_I_CSV_WEERDATA, engine],                                      "FactMeteo Aanvullen..."),
        (load_fact_employee_travel,    [FILE_I_CSV_FIETSVERGOEDINGEN_PERSONEEL_HOGENT_2024_2025, engine],  "FactEmployeeTravel Aanvullen..."),
        (load_fact_department,  [FILE_I_CSV_AANTALLEN_PER_ENTITEIT, engine],                        "FactDepartment Aanvullen...")
        # TODO
        # FactStudentMobility
    ]

    def execute_tasks(tasks, section_name):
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
    execute_tasks(fact_tasks, "fact")

    log_message("DWH update voltooid", "TIJD")
    print_seperator("─", pos="bottom")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-q", "--quiet", action="store_true")

    args = parser.parse_args()

    if args.quiet:
        sys.stdout = open(os.devnull, 'w')

    print_banner("ETL", color=Color.YELLOW, bordered=False)
    run_dwh_update()

    # TODO
    # sommige csv bestanden wipen als dwh succesvol is geupdated
