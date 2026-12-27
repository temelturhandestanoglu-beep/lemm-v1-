#!/usr/bin/env bash
set -euo pipefail
lab=$1
model=$2
source "$lab/env.sh"
out="$lab/clips"
mkdir -p "$out"
cp "$lab"/depth42/build/build.json "$out/host.json"
cp "$lab"/large/wave-*/verified.json "$out/wave.json"
cp "$lab"/range/run-*/probe1.log "$out/range.log"
jobs=()
# Alphabetical order is also the order of the independently serialized JSON blocks.
for policy in full gain none; do
    for power in 1 2 3; do
        map=normal; route=$policy
        if [[ $policy == none ]]; then
            # At <=2, gain ignores the map. Include a separate input without depth at 3.
            [[ $power == 3 ]] || continue
            map=none; route=gain
        fi
        for scene in bare stripe; do
            label=${policy:0:1}$power${scene:0:1}
            jobs+=(--job v3 "$power" "$scene" "$map" "$route" "$label")
        done
    done
done
python3 -B "$lab/run_depth.py" "$model" "$out/a" "${jobs[@]}" &
first=$!
python3 -B "$lab/run_depth.py" "$model" "$out/b" "${jobs[@]}" &
second=$!
rc=0
wait "$first" || rc=1
wait "$second" || rc=1
if ((rc)); then
    for f in "$out"/{a,b}/run.log; do tail -n 22 "$f" || true; done
    exit 1
fi
python3 -B - "$out" <<'PY'
from pathlib import Path
import json,sys
root=Path(sys.argv[1])
a,b=[json.loads((root/name/'record.json').read_text()) for name in 'ab']
for k in ('driver','build','weights','pair','jobs','env','binary','model'):
    if a[k]!=b[k]: raise ValueError(k)
if len(a['blocks'])!=14 or a['blocks'].keys()!=b['blocks'].keys():
    raise ValueError('unpaired')
for name,block in a['blocks'].items():
    for k,v in block.items():
        if k!='block_sha256' and b['blocks'][name][k]!=v: raise ValueError((name,k))
    file=name+'.rgba'
    if (root/'a'/file).read_bytes()!=(root/'b'/file).read_bytes(): raise ValueError(name)
print('PASS',a['model'],'14 paired clips x 8 frames. 252 network calls. No GPU timing.')
PY
sha256sum -c arastirma/sade-v4/v3.sha256

