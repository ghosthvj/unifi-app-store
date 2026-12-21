#!/bin/sh
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
rc=0
python3 -IB ./comando.py --copiar || rc=$?
printf '\nPulsa Intro para cerrar '
read -r _ || true
exit "$rc"
