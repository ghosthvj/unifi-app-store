#!/bin/bash
# Todo el lanzamiento forma una única orden. Una descarga cortada no la ejecuta.
(
set -euo pipefail
umask 077
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
version='@VERSION@'
digest='@DIGEST@'
url='@URL@'
parent=/data
if [[ ${1-} == --comprobar ]]; then
    parent=/tmp
elif [[ $EUID != 0 || ! -d /data || ! -d /run/systemd/system ]] || ! command -v ubnt-device-info >/dev/null; then
    echo 'Abre Debug o SSH como administrador de tu router UniFi.' >&2
    exit 1
elif ! ( : </dev/tty ) 2>/dev/null; then
    echo 'Necesitas una consola interactiva para el asistente.' >&2
    exit 1
fi
for tool in bash curl python3 sha256sum; do
    command -v "$tool" >/dev/null || { echo "Falta $tool en el equipo." >&2; exit 1; }
done
d=$(mktemp -d "$parent/.unifi-inicio.XXXXXXXX")
trap 'cd /; rm -r -- "$d"' EXIT
trap 'exit 1' HUP TERM INT
cd "$d"
echo "Descargando UniFi App Store $version…"
@AUTH@curl -q @CONFIG@--user-agent "UniFi-App-Store/$version (+https://unifi.jonatancastro.com/)" --proto '=https' --max-time 150 --retry 2 --max-filesize 25165824 -fsS "$url" -o app.zip
unset UNIFI_ENSAYO
echo "$digest  app.zip" | sha256sum -c --quiet
python3 -IB -m zipfile -e app.zip .
cd "UniFi-App-Store-$version"
sha256sum --quiet -c SHA256SUMS
if [[ ${1-} == --comprobar ]]; then
    bash -n instalar-router.sh
    python3 -EsB -c 'import router,sys; assert router.ucg.VERSION==sys.argv[1]' "$version"
    printf '1,2\n\n\n\nINSTALAR\n' | python3 -EsB instalar.py --demo-asistente
else
    bash ./instalar-router.sh </dev/tty
fi
)
