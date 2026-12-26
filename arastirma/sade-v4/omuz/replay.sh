#!/usr/bin/env bash
# Use the repository root and original V3 SPIR-V files, never a live game directory.
set -euo pipefail
here=arastirma/sade-v4/omuz
base=${1:?V3 SPIR-V directory}
out=${2:?empty output directory}
mkdir -p "$out"
sha256sum -c arastirma/sade-v4/v3.sha256
for mode in base alt;do
    for key in first second third fourth fifth sixth;do
        log="$out/$key-$mode.txt"
        [[ ! -e "$log" && ! -e "$log.full" ]]
        EDIT="$mode" bash "$here/run.sh" "$base" "$key" 2>&1 | tee "$log.full"
        grep -E '^(I(ROW|COLOR|ACTIVE|LOCK|DONE)|K(PATH|PART|ROW|ACTIVE|DONE)|P(ROW|DONE)|J(PATH|PART|ROW|DONE)|MSTART|A(START|FIELDS|AGE|ROW|DONE|LOCK)|RROW) ' "$log.full" > "$log"
        cmp "$here/evidence/$key-$mode.txt" "$log"
    done
done
