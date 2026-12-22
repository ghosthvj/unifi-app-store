#!/bin/sh
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
rc=0
python3 -IB ./command.py --copy || rc=$?
printf '\nPress Enter to close '
read -r _ || true
exit "$rc"
