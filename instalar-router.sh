#!/bin/bash
set -euo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
umask 077
cd "$(dirname -- "$0")"
[[ $(id -u) == 0 && -d /data && -d /run/systemd/system ]] || { echo "Abre Debug o entra por SSH en la consola UniFi." >&2; exit 1; }
command -v ubnt-device-info >/dev/null || { echo "No se reconoce la consola UniFi." >&2; exit 1; }
python3 -IBc 'import sys; sys.exit(sys.version_info < (3,9))' || { echo "Hace falta Python 3.9 o posterior en el gateway." >&2; exit 1; }
if [[ -f SHA256SUMS ]]; then sha256sum --quiet -c SHA256SUMS; fi
if (( $# )); then exec python3 -EsB ./instalar.py "$@"; fi
exec python3 -EsB ./router.py
