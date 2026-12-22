#!/usr/bin/env bash
# Run only for a tested version tag. Replays verify the existing release.
set -euo pipefail
tag=${GITHUB_REF_NAME:?}
[[ $tag =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]] || exit 2
[[ $GITHUB_REF == "refs/tags/$tag" && $GITHUB_EVENT_NAME == push ]] || exit 2
[[ $(git rev-parse HEAD) == "$GITHUB_SHA" ]] || exit 2
[[ $(gh api "repos/$GITHUB_REPOSITORY/commits/$tag" --jq .sha) == "$GITHUB_SHA" ]] || exit 2
if ! gh release view "$tag" --json id >/dev/null; then
    gh run download "$GITHUB_RUN_ID" --name "${BUNDLE:?}" --dir dist
    name="UniFi-App-Store-${tag#v}"
    # Recheck the archive and regenerate notes from the tagged changelog.
    python3 -IB ci/verify.py package --tag "$tag"
    gh release create "$tag" --verify-tag --prerelease \
        --title "UniFi App Store ${tag#v}" --notes-file dist/notes.md \
        "dist/$name.zip" "dist/$name.zip.sha256"
fi
python3 -IB ci/verify.py release --tag "$tag"
