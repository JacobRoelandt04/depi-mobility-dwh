import os
import sys
from etl_location import load_dim_location
from etl_bluebike import load_dim_bluebike, load_fact_bluebike
from etl_nmbs import load_dim_nmbs, load_fact_nmbs

class Color:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    PURPLE = '\033[95m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

#Paden
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIM_LOCATION = os.path.join(project_root, "data", "DimLocation.csv")
DIM_BLUEBIKE_STATION = os.path.join(project_root, "data", "bluebike", "DimBlueBikeStation.csv")
FACT_BLUEBIKE_AVAILABILITY = os.path.join(project_root, "data", "bluebike", "FactBlueBikeAvailability.csv")
DIM_NMBS_STATION = os.path.join(project_root, "data", "nmbs", "DimNMBSStation.csv")
FACT_NMBS_Arrivals = os.path.join(project_root, "data", "nmbs", "FactNMBSArrivals.csv")

def log_message(message, type="INFO", newline_prepend=0, newline_append=0):
    colors = {"INFO": Color.BLUE, "FOUT": Color.RED, "WAARSCHUWING": Color.YELLOW, "SUCCES": Color.GREEN, "LADEN": Color.PURPLE}
    sys.stdout.write('\r' + ' ' * 80 + '\r')
    sys.stdout.flush()
    print(f"{"\n" * newline_prepend}{colors.get(type, Color.RESET)}[{type}]{Color.RESET} {message}{"\n" * newline_append}")

def run_dwh_update():
    log_message("DWH update gestart...", "INFO", 0, 1)
    
    log_message(os.path.basename(DIM_LOCATION), "LADEN")
    load_dim_location(DIM_LOCATION)

    log_message(os.path.basename(DIM_BLUEBIKE_STATION), "LADEN")
    load_dim_bluebike(DIM_BLUEBIKE_STATION)
    
    log_message(os.path.basename(DIM_NMBS_STATION), "LADEN")
    load_dim_nmbs(DIM_NMBS_STATION)
    
    log_message(os.path.basename(FACT_BLUEBIKE_AVAILABILITY), "LADEN")
    load_fact_bluebike(FACT_BLUEBIKE_AVAILABILITY)
    
    log_message(os.path.basename(FACT_NMBS_Arrivals), "LADEN")
    load_fact_nmbs(FACT_NMBS_Arrivals)
    
    log_message("DWH update voltooid", "SUCCES", 1)

if __name__ == "__main__":
    run_dwh_update()
    
    # TODO
    # csv bestanden wipen als dwh succesvol is geupdated