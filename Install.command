#!/bin/sh
cd "$(dirname "$0")" || exit 1
rc=0
sh ./setup.sh "$@" || rc=$?
printf '\nPress Enter to close '
read -r _ || true
exit "$rc"

