import sys
import os
import csv
from datetime import datetime

class Color:
    BLACK = '\033[30m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    MAGENTA = '\033[35m'
    CYAN = '\033[36m'
    WHITE = '\033[37m'

    BRIGHT_RED = '\033[91m'
    BRIGHT_GREEN = '\033[92m'
    BRIGHT_YELLOW = '\033[93m'
    BRIGHT_BLUE = '\033[94m'
    BRIGHT_MAGENTA = '\033[95m'
    BRIGHT_CYAN = '\033[96m'
    BRIGHT_WHITE = '\033[97m'

    RESET = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    ITALIC = '\033[3m'

def log_message(message, type="INFO", newline_prepend=0, newline_append=0, color="", tabs=0, current=0, max=0, result=0, result_spacing=32, sep_top=False, sep_bottom=False, sep_char="=", sep_length=30, sep_color=Color.BLACK, sep_title=None):
    if not hasattr(log_message, "active_progress"):
        log_message.active_progress = ""

    colors = {"INFO": Color.BLUE, "FOUT": Color.RED, "WAARSCHUWING": Color.YELLOW, "SUCCES": Color.GREEN, "LADEN": Color.CYAN, "RESULTAAT": Color.MAGENTA, "TIJD": Color.YELLOW, "VOORTGANG": Color.CYAN}
    
    pre = '\n' * newline_prepend
    post = '\n' * newline_append
    indent = " " * (tabs * 4)
    if color == "":
        color = colors.get(type, Color.RESET)

    CLEAR_LINE = '\033[2K'
    CURSOR_UP = '\033[1A'

    if log_message.active_progress:
        lines_to_clear = log_message.active_progress.count('\n')
        clear_seq = f"\r{CLEAR_LINE}" + f"{CURSOR_UP}\r{CLEAR_LINE}" * lines_to_clear
        sys.stdout.write(clear_seq)

    if type == "VOORTGANG":
        progress = f"{current}/{max}"
        max_brackets_width = 8
        
        progress_line = f"{indent}{color}[{progress:^{max_brackets_width}}]{Color.RESET}  {message}"
        
        block_lines = []
        
        if sep_top or sep_bottom:
            if sep_title:
                sep_str = f"{indent}{sep_color}{f' {sep_title} '.center(sep_length, sep_char)}{Color.RESET}"
            else:
                sep_str = f"{indent}{sep_color}{sep_char * sep_length}{Color.RESET}"
        
        if sep_top:
            block_lines.append(sep_str)
            
        block_lines.append(progress_line)
        
        if sep_bottom:
            block_lines.append(sep_str)
            
        core_block = "\n".join(block_lines)
        progress_str = f"{pre}{core_block}{post}"
        
        log_message.active_progress = progress_str

        sys.stdout.write(f"\r{progress_str}")
        sys.stdout.flush()

        if current == max and max > 0:
            sys.stdout.write('\n')
            log_message.active_progress = ""

    else:
        if type == "RESULTAAT":
            compensation = len(type) % 2
            max_brackets_width = 8 - compensation
            output_str = f"{pre}{indent}{color}[{type:^{max_brackets_width}}]{Color.RESET}{' ' * (1 -compensation)} {f'{message}:':<{result_spacing}} {result:<4}{post}"
        elif type == "TIJD":
            nu = datetime.now().strftime('%H:%M:%S')
            compensation = len(nu) % 2
            max_brackets_width = 8 - compensation
            output_str = f"{pre}{indent}{color}[{nu:^{max_brackets_width}}]{Color.RESET}{' ' * (1 -compensation)} {message}{post}"
        else:
            compensation = len(type) % 2
            max_brackets_width = 8 - compensation
            output_str = f"{pre}{indent}{color}[{type:^{max_brackets_width}}]{Color.RESET}{' ' * (1 -compensation)} {message}{post}"

        sys.stdout.write(f"\r{output_str}\n")
        
        if log_message.active_progress:
            sys.stdout.write(f"\r{log_message.active_progress}")
            
        sys.stdout.flush()

def print_banner(banner="DEFAULT", color=Color.BLUE):
    banners = {
        "BLUEBIKE": "\n+========================+\n| ╔╗ ╦  ╦ ╦╔═╗╔╗ ╦╦╔═╔═╗ |\n| ╠╩╗║  ║ ║║╣ ╠╩╗║╠╩╗║╣  |\n| ╚═╝╩═╝╚═╝╚═╝╚═╝╩╩ ╩╚═╝ |\n+========================+\n",
        "NMBS": "\n+-------------------------------------+\n|   _  _    __  __     ___      ___   |\n|  | \\| |  |  \\/  |   | _ )    / __|  |\n|  | .` |  | |\\/| |   | _ \\    \\__ \\  |\n|  |_|\\_|  |_|__|_|   |___/    |___/  |\n| _|\"\"\"\"\"| _|\"\"\"\"\"| _|\"\"\"\"\"| _|\"\"\"\"\"| |\n| \"`-0-0-' \"`-0-0-' \"`-0-0-' \"`-0-0-' |\n+-------------------------------------+\n",
        "METEO": "\n+===============================================+\n|  _______  _______  _______  _______  _______  |\n| (_______)(_______)(_______)(_______)(_______) |\n|  _  _  _  _____       _     _____    _     _  |\n| | ||_|| ||  ___)     | |   |  ___)  | |   | | |\n| | |   | || |_____    | |   | |_____ | |___| | |\n| |_|   |_||_______)   |_|   |_______) \\_____/  |\n+===============================================+\n",
        "DEFAULT": "\n+==============+\n| ╔╗╔╔═╗╔╗╔╔═╗ |\n| ║║║║ ║║║║║╣  |\n| ╝╚╝╚═╝╝╚╝╚═╝ |\n+==============+\n"
    }

    print(f"{color}{banners[banner]}{Color.RESET}")


def print_seperator(char="=", length=30, color=Color.BLACK, newline_prepend=0, newline_append=0, title=None):
    sys.stdout.write('\r' + ' ' * 80 + '\r')
    sys.stdout.flush()
    
    pre = '\n' * newline_prepend
    post = '\n' * newline_append
    
    if title:
        seperator = f" {title} ".center(length, char)
    else:
        seperator = char * length
        
    print(f"{pre}{color}{seperator}{Color.RESET}{post}")

def print_station_differences(current_stations, latest_data):
    """
    Voor bluebike
    Enkel in verbose modus. Heeft verder geen functionele bijdrage
    """
    previous_dict = {}
    
    if os.path.isfile(latest_data):
        try:
            with open(latest_data, mode='r', encoding='utf-8') as file:
                reader = csv.DictReader(file)
                for row in reader:
                    station_id = row.get("StationID")
                    if station_id:
                        previous_dict[station_id] = {
                            'bikes_available': int(row.get("AvailableBikes", 0)),
                            'capacity': int(row.get("Capacity", 0))
                        }
        except Exception as error:
            log_message(f"Inlezen van LatestBlueBikeData.csv mislukt: {error}", "FOUT")

    changes_data = []
    
    for current in current_stations:
        station_id = current['id']
        name = current['name']
        new_count = current['bikes_available']
        capacity = current['capacity']
        
        if station_id in previous_dict:
            old_count = previous_dict[station_id]['bikes_available']
            diff = new_count - old_count
            
            if diff > 0:
                changes_data.append((name, '+', Color.GREEN, f"+{diff:<2} | {old_count:>3} / {capacity:<3} -> {new_count:>3} / {capacity:<3}"))
            elif diff < 0:
                changes_data.append((name, '-', Color.RED, f"{diff:<2} | {old_count:>3} / {capacity:<3} -> {new_count:>3} / {capacity:<3}"))
        else:
            changes_data.append((name, '?', Color.CYAN, f"Nieuw station ({new_count:>3} fietsen / max {capacity:>3})"))
            
    changes_data.sort(key=lambda x: x[0].lower())
    
    if changes_data:
        max_name_len = max(len(item[0]) for item in changes_data) if changes_data else 20
        
        # print(f"{Color.BOLD}------------------------------------ WIJZIGINGEN ------------------------------------{Color.RESET}")
        print_seperator("-", 70, title="WIJZIGINGEN")
        for name, prefix, color, values_str in changes_data:
            print(f"{color}{prefix} {name:<{max_name_len}} :{Color.RESET} {color}{values_str}{Color.RESET}")
            
    total_available = sum(st['bikes_available'] for st in current_stations)
    total_in_use = sum(st['bikes_in_use'] for st in current_stations)
    total_capacity = sum(st['capacity'] for st in current_stations)

    # print(f"{Color.BOLD}------------------------------------- TOTALEN ---------------------------------------{Color.RESET}")
    print_seperator("-", 70, title="TOTALEN")
    print(f" {Color.GREEN}{'Beschikbare fietsen':<20}{Color.RESET}: {total_available}")
    print(f" {Color.RED}{'Gebruikte fietsen':<20}{Color.RESET}: {total_in_use}")
    print(f" {Color.BLUE}{'Inzetbare fietsen':<20}{Color.RESET}: {total_available + total_in_use}")
    print(f" {Color.MAGENTA}{'Totale capaciteit':<20}{Color.RESET}: {total_capacity}")
    # print(f"{Color.BOLD}-------------------------------------------------------------------------------------{Color.RESET}")
    print_seperator("-", 70)