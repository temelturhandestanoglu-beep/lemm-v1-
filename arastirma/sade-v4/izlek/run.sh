#!/usr/bin/env bash
set -euo pipefail
fixture=$(mktemp)
trap 'rm -f -- "$fixture"' EXIT
python3 -B arastirma/sade-v4/izlek/series.py "${2:?phase}" > "$fixture"
bash "$fixture" "${1:?V3 SPIR-V directory}"
