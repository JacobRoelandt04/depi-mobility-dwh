import sys

class Color:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    PURPLE = '\033[95m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

def log_message(message, type="INFO", newline_prepend=0, newline_append=0, tabs=0):
    colors = {"INFO": Color.BLUE, "FOUT": Color.RED, "WAARSCHUWING": Color.YELLOW, "SUCCES": Color.GREEN, "LADEN": Color.CYAN, "RESULTAAT": Color.PURPLE}
    sys.stdout.write('\r' + ' ' * 80 + '\r')
    sys.stdout.flush()
    pre = '\n' * newline_prepend
    post = '\n' * newline_append
    tabs = '\t' * tabs
    color = colors.get(type, Color.RESET)
    print(f"{pre}{tabs}{color}[{type}]{Color.RESET} {message}{post}")

def print_banner(banner="DEFAULT",  color=Color.BLUE):
    banners = {
        "ETL": "\n+===========+\n| ╔═╗╔╦╗╦   |\n| ║╣  ║ ║   |\n| ╚═╝ ╩ ╩═╝ |\n+===========+\n",
        "dim":"\n+=========+\n| ┌┬┐┬┌┬┐ |\n|  ││││││ |\n| ─┴┘┴┴ ┴ |\n+=========+\n",
        "fact":"\n+==============+\n| ┌─┐┌─┐┌─┐┌┬┐ |\n| ├┤ ├─┤│   │  |\n| └  ┴ ┴└─┘ ┴  |\n+==============+\n",
        "DEFAULT": "\n+==============+\n| ╔╗╔╔═╗╔╗╔╔═╗ |\n| ║║║║ ║║║║║╣  |\n| ╝╚╝╚═╝╝╚╝╚═╝ |\n+==============+\n"
    }

    print(f"{color}{banners[banner]}{Color.RESET}")