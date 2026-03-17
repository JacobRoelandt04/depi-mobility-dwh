import sys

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

def log_message(message, type="INFO", newline_prepend=0, newline_append=0, tabs=0):
    colors = {"INFO": Color.BLUE, "FOUT": Color.RED, "WAARSCHUWING": Color.YELLOW, "SUCCES": Color.GREEN, "LADEN": Color.CYAN, "RESULTAAT": Color.MAGENTA}
    sys.stdout.write('\r' + ' ' * 80 + '\r')
    sys.stdout.flush()
    pre = '\n' * newline_prepend
    post = '\n' * newline_append
    compensation = len(type) % 2
    max_brackets_width = 8 - compensation
    indent = " " * (tabs * 4)
    color = colors.get(type, Color.RESET)
    print(f"{pre}{indent}{color}[{type:^{max_brackets_width}}]{Color.RESET} {message}{post}")

def print_banner(banner="DEFAULT", color=Color.BLUE):
    banners = {
        "ETL": "\n+===========+\n| ╔═╗╔╦╗╦   |\n| ║╣  ║ ║   |\n| ╚═╝ ╩ ╩═╝ |\n+===========+\n",
        "dim":"\n+---------+\n| ┌┬┐┬┌┬┐ |\n|  ││││││ |\n| ─┴┘┴┴ ┴ |\n+---------+\n",
        "fact":"\n+--------------+\n| ┌─┐┌─┐┌─┐┌┬┐ |\n| ├┤ ├─┤│   │  |\n| └  ┴ ┴└─┘ ┴  |\n+--------------+\n",
        "DEFAULT": "\n+==============+\n| ╔╗╔╔═╗╔╗╔╔═╗ |\n| ║║║║ ║║║║║╣  |\n| ╝╚╝╚═╝╝╚╝╚═╝ |\n+==============+\n"
    }

    print(f"{color}{banners[banner]}{Color.RESET}")