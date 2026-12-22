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
python3 -IB - "$url" <<'DOWNLOAD'
import os, sys, urllib.request, urllib.error

class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

headers = {'User-Agent': 'UniFi-App-Store/1.0 (+https://unifi.jonatancastro.com/)'}
@AUTH@
request = urllib.request.Request(sys.argv[1], headers=headers)
try:
    with urllib.request.build_opener(Direct).open(request, timeout=60) as response, open('app.zip','xb') as dst:
        if response.status != 200 or response.headers.get_content_type() != 'application/zip':
            sys.exit('El servidor no devolvió el instalador.')
        while True:
            chunk = response.read(262144)
            if not chunk:
                break
            if dst.tell() + len(chunk) > 25 * 1024**2:
                sys.exit('El archivo supera el tamaño admitido.')
            dst.write(chunk)
except urllib.error.HTTPError as error:
    sys.exit('Descarga interrumpida. HTTP '+str(error.code))
except (OSError,urllib.error.URLError):
    sys.exit('No se pudo completar la descarga por HTTPS. Inténtalo más tarde.')
DOWNLOAD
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
