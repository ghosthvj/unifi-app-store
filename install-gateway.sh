#!/bin/bash
set -euo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
umask 077
cd "$(dirname -- "$0")"
[[ $(id -u) == 0 && -d /data && -d /run/systemd/system ]] || { echo "Open Debug or sign in to the UniFi console over SSH." >&2; exit 1; }
command -v ubnt-device-info >/dev/null || { echo "Unrecognized UniFi console." >&2; exit 1; }
python3 -IBc 'import sys; sys.exit(sys.version_info < (3,9))' || { echo "Python 3.9 or later required on the gateway." >&2; exit 1; }
if [[ -f SHA256SUMS ]]; then sha256sum --quiet -c SHA256SUMS; fi
if [[ ${1:-} == --add || ${1:-} == --new ]]; then exec python3 -EsB ./router.py "$@"; fi
if (( $# )); then exec python3 -EsB ./wizard.py "$@"; fi
exec python3 -EsB ./router.py
