#!/bin/sh
cd "$(dirname "$0")" || exit 1
rc=0
sh ./instalar.sh "$@" || rc=$?
printf '\nPulsa Intro para cerrar '
read -r _ || true
exit "$rc"

