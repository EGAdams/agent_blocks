#!/usr/bin/env bash

trap 'exit 0' INT TERM

# Dad's physical console shares the Bridge display formatter and settings.
if [[ -t 1 && $(hostname) == dadscomputer && $(tty <&1) == /dev/tty1 ]]; then
    script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || exit 1
    dad_formatter() {
        PYTHONPATH="$script_dir/adws" python3 -B -c '
import sys
from dad_pty_demo import CLEAR, format_display

try:
    rows, columns = map(int, sys.argv[1:])
    sys.stdout.buffer.write(format_display(CLEAR + sys.stdin.buffer.read(), columns=columns, rows=rows))
except ValueError as error:
    sys.exit(str(error))
' "$dad_rows" "$dad_columns"
    }
fi

checks=(uptime memory disk processes load 'ls -lart')
previous=-1

show_check() {
    printf '%s  |  %s  |  Ctrl+C to exit\n\n' "$(date '+%H:%M:%S')" "$1"

    case $1 in
        uptime) uptime ;;
        memory) free -h ;;
        disk) df -h -l ;;
        processes) ps -eo pid,comm,%cpu,%mem --sort=-%cpu | head -n 11 ;;
        load) cat /proc/loadavg ;;
        'ls -lart') ls -lart ;;
    esac
}

while true; do
    choice=$((RANDOM % ${#checks[@]}))
    if (( choice == previous )); then
        continue
    fi
    previous=$choice

    if declare -F dad_formatter >/dev/null; then
        read -r dad_rows dad_columns < <(stty size <&1) || exit 1
        show_check "${checks[choice]}" 2>&1 | dad_formatter || exit 1
    else
        if [[ -t 1 && ${TERM:-dumb} != dumb ]]; then
            printf '\033[H\033[2J'
        fi
        show_check "${checks[choice]}"
    fi

    sleep 3
done
