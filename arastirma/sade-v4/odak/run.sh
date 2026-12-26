#!/usr/bin/env bash
set -euo pipefail
dir=arastirma/sade-v4/odak
folder=$(mktemp -d)
trap 'rm -rf -- "$folder"' EXIT
base=${1:?V3 SPIR-V folder}
phase=${2:-centre}
net=${EDIT:-base}
[[ $net == base || $net == alt ]]
python3 -B "$dir/series.py" "$phase" > "$folder/replay.sh"
bash "$folder/replay.sh" "$base" 2>&1 | tee "$folder/run.log"
grep -E '^(MSTART|ASTART|[IPAKJ](ROW|DONE|LOCK)|[IK]ACTIVE|ICOLOR|RROW|AFIELDS|AAGE|[JK]PA(TH|RT)) ' "$folder/run.log" > "$folder/report"
[[ $(wc -l < "$folder/report") == 691 ]]
target="${OUT:-$dir/evidence}/$phase-$net.txt"
if [[ -e "$target" ]]; then
    cmp "$folder/report" "$target"
else
    cp "$folder/report" "$target"
fi
