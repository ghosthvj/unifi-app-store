#!/bin/bash
# UniFi App Store. Punto de entrada para una publicación de GitHub accesible por HTTPS.
# El modo privado genera una orden con enlace temporal y la huella exacta del ZIP.
set -euo pipefail
umask 077
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
version=1.4.10
root="UniFi-App-Store-$version"
base="https://github.com/jcastro/unifi-app-store/releases/download/v$version"
[[ $EUID = 0 && -d /data && -d /run/systemd/system ]] || { echo 'Abre la consola del gateway como administrador.' >&2; exit 1; }
[[ -t 0 && -t 1 ]] || { echo 'Pega la línea en una terminal interactiva del gateway.' >&2; exit 1; }
for tool in curl python3 sha256sum ubnt-device-info; do command -v "$tool" >/dev/null || { echo "Falta $tool en el gateway." >&2; exit 1; }; done
tmp=$(mktemp -d /data/.unifi-app-install.XXXXXXXX)
trap 'cd /data; rm -r -- "$tmp"' EXIT
trap 'exit 1' INT TERM HUP
cd "$tmp"
fetch(){ curl -q --proto '=https' --proto-redir '=https' --max-time 150 --retry 1 --max-filesize 33554432 -fsSL "$1" -o "$2"; }
echo "Descargando UniFi App Store $version en el gateway…"
if ! fetch "$base/$root.zip.sha256" check;then
    echo 'La publicación no es accesible. Si el repositorio sigue privado usa el comando temporal del propietario.' >&2
    exit 1
fi
read -r digest file < check
[[ "$file" = "$root.zip" && $digest =~ ^[a-f0-9]{64}$ ]] || { echo "La suma publicada no es válida." >&2; exit 1; }
fetch "$base/$file" package.zip
echo "$digest  package.zip" | sha256sum -c --quiet
python3 -IB -m zipfile -e package.zip .
cd "$root"
bash ./instalar-router.sh </dev/tty
