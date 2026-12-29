#!/usr/bin/env bash
# Retrieve the exact original ZIP from the read-only source in the maintenance record.
# Run from a checkout, in a fresh job-specific temp directory. Do not extract before verification.
set -euo pipefail
version=$1
dest=$2
case "$version" in
    2.1.19) id=17873061821; size=425732672; hash=1cece6cf5deb8fc5e1234eb1130c853fb0b003cee8d1304c8c76f364191cffda ;;
    2.1.20) id=release; size=425753596; hash=1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c ;;
    2.1.21) id=18039665034; size=425775609; hash=c210936074d3862b5467ac905cf892b50c9c170ef94438c749040bacc885feea ;;
    2.1.22) id=18159712774; size=392057798; hash=5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759 ;;
    *) echo 'No registered installer' >&2; exit 1 ;;
esac
test "$GITHUB_REPOSITORY" = temelturhandestanoglu-beep/lemm-v1-
if [[ $id == release ]]; then
    curl -fsSL --proto '=https' --proto-redir '=https' --retry 3 "https://github.com/$GITHUB_REPOSITORY/releases/download/lemmylevni-$version/Lemmylevni-$version-Tam-Kurulum.zip" -o "$dest"
else
    # The hosted CI job has actions: read only. curl strips authorization when changing host.
    curl -fsSL --proto '=https' --proto-redir '=https' --retry 3 -H "Authorization: Bearer ${GH_TOKEN:?}" \
        "https://api.github.com/repos/$GITHUB_REPOSITORY/actions/artifacts/$id/zip" -o "$dest"
fi
test "$(wc -c < "$dest")" -eq "$size"
test "$(sha256sum < "$dest" | cut -d' ' -f1)" = "$hash"
echo "VERIFIED_INPUT $version $id $size $hash"
