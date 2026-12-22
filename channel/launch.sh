#!/bin/bash
# The shell waits for the full block before running it.
(
set -euo pipefail
umask 077
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
version='@VERSION@'
digest='@DIGEST@'
url='@URL@'
parent=/data
if [[ ${1-} == --check ]]; then
    parent=/tmp
elif [[ $EUID != 0 || ! -d /data || ! -d /run/systemd/system ]] || ! command -v ubnt-device-info >/dev/null; then
    echo 'Open Debug or SSH as an administrator on your UniFi router.' >&2
    exit 1
elif ! ( : </dev/tty ) 2>/dev/null; then
    echo 'The wizard requires an interactive console.' >&2
    exit 1
fi
for tool in bash curl python3 sha256sum; do
    command -v "$tool" >/dev/null || { echo "Missing $tool on this device." >&2; exit 1; }
done
d=$(mktemp -d "$parent/.unifi-launch.XXXXXXXX")
trap 'cd /; rm -r -- "$d"' EXIT
trap 'exit 1' HUP TERM INT
cd "$d"
echo "Downloading UniFi App Store $version…"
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
            sys.exit('The server did not return the installer.')
        while True:
            chunk = response.read(262144)
            if not chunk:
                break
            if dst.tell() + len(chunk) > 25 * 1024**2:
                sys.exit('The download exceeds the size limit.')
            dst.write(chunk)
except urllib.error.HTTPError as error:
    sys.exit('Download interrupted. HTTP '+str(error.code))
except (OSError,urllib.error.URLError):
    sys.exit('HTTPS download failed. Try again later.')
DOWNLOAD
unset UNIFI_PREVIEW
echo "$digest  app.zip" | sha256sum -c --quiet
python3 -IB -m zipfile -e app.zip .
cd "UniFi-App-Store-$version"
sha256sum --quiet -c SHA256SUMS
if [[ ${1-} == --check ]]; then
    bash -n install-gateway.sh
    python3 -EsB -c 'import router,sys; assert router.ucg.VERSION==sys.argv[1]' "$version"
    for app in 1 2; do
        printf '%s\n\nINSTALL\n' "$app" | python3 -EsB wizard.py --demo-wizard
    done
else
    bash ./install-gateway.sh </dev/tty
fi
)
