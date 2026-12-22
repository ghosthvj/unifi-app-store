#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
if ! command -v python3 >/dev/null || ! python3 -c 'import sys; sys.exit(sys.version_info < (3,9))'; then
    echo "Install Python 3.9 or later from https://www.python.org/downloads/ and reopen the wizard." >&2
    exit 1
fi
if [ "$#" -gt 0 ]; then
    exec python3 -EsB ./wizard.py "$@"
fi
if [ "$(uname -s)" = Linux ] && [ -d /run/systemd/system ] && [ -d /data ] && command -v ubnt-device-info >/dev/null; then
    exec /bin/bash ./install-gateway.sh
fi
exec python3 -B ./wizard.py

