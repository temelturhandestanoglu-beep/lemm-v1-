#!/usr/bin/env bash
# Run at the repository root with a separate directory of original V3 SPIR-V files.
set -euo pipefail
here=arastirma/sade-v4/isik
base=${1:?V3 SPIR-V directory}
out=${2:?empty output directory}
mkdir -p "$out"
sha256sum -c arastirma/sade-v4/v3.sha256
for mode in base alt;do
    for trial in "batch early" "second late" "third texture";do
        read -r file key <<< "$trial"
        log="$out/$key-$mode.txt"
        [[ ! -e "$log" && ! -e "$log.full" ]]
        EDIT="$mode" bash "$here/$file.sh" "$base" 2>&1 | tee "$log.full"
        grep -E '^(I(ROW|COLOR|ACTIVE|LOCK|DONE)|K(ROW|ACTIVE|DONE)|P(ROW|DONE)|MSTART|A(START|FIELDS|AGE|ROW|DONE|LOCK)) ' "$log.full" > "$log"
        cmp "$here/evidence/$key-$mode.txt" "$log"
    done
done
