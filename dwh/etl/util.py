import sys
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

def log_message(message, type="INFO", newline_prepend=0, newline_append=0, color="", tabs=0, current=0, max=0, seperator=("", 0), result=0, result_spacing=32):
    if not hasattr(log_message, "active_progress"):
        log_message.active_progress = ""

    colors = {"INFO": Color.BLUE, "FOUT": Color.RED, "WAARSCHUWING": Color.YELLOW, "SUCCES": Color.GREEN, "LADEN": Color.CYAN, "RESULTAAT": Color.MAGENTA, "TIJD": Color.YELLOW, "VOORTGANG": Color.CYAN}
    
    pre = '\n' * newline_prepend
    post = '\n' * newline_append
    indent = " " * (tabs * 4)
    if color == "":
        color = colors.get(type, Color.RESET)

    CLEAR_LINE = '\033[2K'

    if type == "VOORTGANG":
        progress = f"{current}/{max}"
        max_brackets_width = 8
        if seperator != ("", 0):
            char, length = seperator
            seperator_str = f"{print_seperator(char, length, get=True)}\n"
        else:
            seperator_str = ""
        progress_str = f"{pre}{indent}{color}[{progress:^{max_brackets_width}}]{Color.RESET}  {message}{post}"
        
        log_message.active_progress = f"{seperator_str}{progress_str}"

        sys.stdout.write(f"\r{CLEAR_LINE}{seperator_str}{progress_str}")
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

        sys.stdout.write(f"\r{CLEAR_LINE}{output_str}\n")
        
        if log_message.active_progress:
            sys.stdout.write(f"\r{CLEAR_LINE}{log_message.active_progress}")
            
        sys.stdout.flush()

def print_banner(banner="DEFAULT", color=Color.BLUE):
    banners = {
        "ETL": "\n+===========+\n| ╔═╗╔╦╗╦   |\n| ║╣  ║ ║   |\n| ╚═╝ ╩ ╩═╝ |\n+===========+\n",
        "dim":"\n+---------+\n| ┌┬┐┬┌┬┐ |\n|  ││││││ |\n| ─┴┘┴┴ ┴ |\n+---------+\n",
        "fact":"\n+--------------+\n| ┌─┐┌─┐┌─┐┌┬┐ |\n| ├┤ ├─┤│   │  |\n| └  ┴ ┴└─┘ ┴  |\n+--------------+\n",
        "DEFAULT": "\n+==============+\n| ╔╗╔╔═╗╔╗╔╔═╗ |\n| ║║║║ ║║║║║╣  |\n| ╝╚╝╚═╝╝╚╝╚═╝ |\n+==============+\n"
    }

    print(f"{color}{banners[banner]}{Color.RESET}")

def print_seperator(char="=", length=30, color=Color.BLACK, newline_prepend=0, newline_append=0, title=None, get=False):
    sys.stdout.write('\r' + ' ' * 80 + '\r')
    sys.stdout.flush()
    
    pre = '\n' * newline_prepend
    post = '\n' * newline_append
    
    if title:
        seperator = f" {title} ".center(length, char)
    else:
        seperator = char * length
    if get:
        return f"{pre}{color}{seperator}{Color.RESET}{post}"
    else:
        print(f"{pre}{color}{seperator}{Color.RESET}{post}")