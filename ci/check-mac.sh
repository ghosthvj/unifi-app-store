#!/usr/bin/env bash
# Run the Mac suite against a clean copy of the exact commit to be released.
set -euo pipefail
if (( $# > 1 )); then
    echo "Usage: bash ci/check-mac.sh [commit-or-tag]" >&2
    exit 2
fi
cd "$(dirname -- "$0")/.."
commit=$(git rev-parse --verify --end-of-options "${1:-HEAD}^{commit}")
work=$(mktemp -d "${TMPDIR:-/tmp}/unifistore-check.XXXXXXXX")
trap 'rm -r -- "$work"' EXIT
git archive "$commit" | tar -xf - -C "$work"
echo "Testing $commit on $(uname -sm)"
(
    cd "$work"
    python3 -EB -m unittest discover -s tests -v
)
