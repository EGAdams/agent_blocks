#!/usr/bin/env bash

trap 'exit 0' INT TERM

checks=(uptime memory disk processes load 'ls -lart')
previous=-1

while true; do
    choice=$((RANDOM % ${#checks[@]}))
    if (( choice == previous )); then
        continue
    fi
    previous=$choice

    if [[ -t 1 && ${TERM:-dumb} != dumb ]]; then
        printf '\033[H\033[2J'
    fi
    printf '%s  |  %s  |  Ctrl+C to exit\n\n' "$(date '+%H:%M:%S')" "${checks[choice]}"

    case ${checks[choice]} in
        uptime) uptime ;;
        memory) free -h ;;
        disk) df -h -l ;;
        processes) ps -eo pid,comm,%cpu,%mem --sort=-%cpu | head -n 11 ;;
        load) cat /proc/loadavg ;;
        'ls -lart') ls -lart ;;
    esac

    sleep 3
done
