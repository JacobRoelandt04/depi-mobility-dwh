import os
import sys
import argparse
from pyprojroot import here
from util import log_message, print_banner, Color
from seed_time_date import check_and_seed_time_date
from etl_location import load_dim_location
from etl_bluebike import load_dim_bluebike, load_fact_bluebike
from etl_nmbs import load_dim_nmbs, load_fact_nmbs
from etl_countings import load_dim_counting_point, load_fact_countings
from etl_employee import load_dim_employee
from etl_weather import load_dim_weatherstation, load_fact_meteo
from db_config import get_engine

#Paden
ROOT_DIR = here()
FILE_I_CSV_DIM_LOCATION =                                   ROOT_DIR / "data" / "DimLocation.csv"
FILE_I_XLS_ZIPCODES_NUM_NL_2025 =                           ROOT_DIR / "data" / "zipcodes_num_nl_2025.xls"
FILE_I_CSV_DIM_BLUEBIKE_STATION =                           ROOT_DIR / "data" / "bluebike" / "DimBlueBikeStation.csv"
FILE_I_CSV_FACT_BLUEBIKE_AVAILABILITY =                     ROOT_DIR / "data" / "bluebike" / "FactBlueBikeAvailability.csv"
FILE_I_CSV_DIM_NMBS_STATION =                               ROOT_DIR / "data" / "nmbs" / "DimNMBSStation.csv"
FILE_I_CSV_FACT_NMBS_Arrivals =                             ROOT_DIR / "data" / "nmbs" / "FactNMBSArrivals.csv"
FILE_I_CSV_TELPALEN_COMPLEET_V4 =                           ROOT_DIR / "data" / "telpalen" / "telpalen_compleet_v4.csv"
FILE_I_CSV_WEERDATA =                                       ROOT_DIR / "data" / "weerdata" / "weerdata.csv"
FILE_I_CSV_FIETSVERGOEDINGEN_PERSONEEL_HOGENT_2024_2025 =   ROOT_DIR / "data" / "fietsvergoedingen_personeel_HOGENT_2024_2025.csv"
FILE_I_CSV_STATION =                                        ROOT_DIR / "data" / "station.csv"

def run_dwh_update():

    engine = get_engine()

    log_message("DWH update gestart...", "INFO")

    # DIM
    print_banner("dim")

    log_message("DimDate en DimTime Checken", "INFO")
    check_and_seed_time_date(engine)

    log_message(FILE_I_CSV_DIM_LOCATION.name, "LADEN", 1)
    load_dim_location(FILE_I_CSV_DIM_LOCATION, engine)

    log_message(FILE_I_CSV_DIM_BLUEBIKE_STATION.name, "LADEN", 1)
    load_dim_bluebike(FILE_I_CSV_DIM_BLUEBIKE_STATION, engine)

    log_message(FILE_I_CSV_DIM_NMBS_STATION.name, "LADEN", 1)
    load_dim_nmbs(FILE_I_CSV_DIM_NMBS_STATION, engine)

    log_message(FILE_I_CSV_TELPALEN_COMPLEET_V4.name, "LADEN", 1)
    load_dim_counting_point(FILE_I_CSV_TELPALEN_COMPLEET_V4, engine)

    log_message(FILE_I_CSV_STATION.name, "LADEN", 1)
    load_dim_weatherstation(FILE_I_CSV_STATION, FILE_I_XLS_ZIPCODES_NUM_NL_2025, FILE_I_CSV_DIM_LOCATION, engine)

    log_message(FILE_I_CSV_FIETSVERGOEDINGEN_PERSONEEL_HOGENT_2024_2025.name, "LADEN", 1)
    load_dim_employee(FILE_I_CSV_FIETSVERGOEDINGEN_PERSONEEL_HOGENT_2024_2025, engine)


    # FACT
    print_banner("fact")

    log_message(FILE_I_CSV_FACT_BLUEBIKE_AVAILABILITY.name, "LADEN")
    load_fact_bluebike(FILE_I_CSV_FACT_BLUEBIKE_AVAILABILITY, engine)

    log_message(FILE_I_CSV_FACT_NMBS_Arrivals.name, "LADEN", 1)
    load_fact_nmbs(FILE_I_CSV_FACT_NMBS_Arrivals, engine)

    log_message(FILE_I_CSV_TELPALEN_COMPLEET_V4.name, "LADEN", 1)
    load_fact_countings(FILE_I_CSV_TELPALEN_COMPLEET_V4, engine)

    log_message(FILE_I_CSV_WEERDATA.name, "LADEN", 1)
    load_fact_meteo(FILE_I_CSV_WEERDATA, engine)

    log_message("DWH update voltooid", "SUCCES", 1)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-q", "--quiet", action="store_true")

    args = parser.parse_args()

    if args.quiet:
        sys.stdout = open(os.devnull, 'w')

    print_banner("ETL", color=Color.YELLOW)
    run_dwh_update()

    # TODO
    # csv bestanden wipen als dwh succesvol is geupdated
