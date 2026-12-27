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
count=14
if [[ ${SADE_SECOND:-0} == 1 ]]; then count=6; fi
# Alphabetical order is also the order of the independently serialized JSON blocks.
for policy in full gain none; do
    if [[ $count == 6 && $policy != gain ]]; then continue; fi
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
# Separate processes may be split across Actions steps to reduce peak memory.
case "${3:-both}" in
    a)
        python3 -B "$lab/run_depth.py" "$model" "$out/a" "${jobs[@]}"
        exit 0 ;;
    b)
        test -s "$out/a/record.json"
        python3 -B "$lab/run_depth.py" "$model" "$out/b" "${jobs[@]}" ;;
    both)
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
        ;;
    *) exit 2 ;;
esac
python3 -B - "$out" "$count" <<'PY'
from pathlib import Path
import json,sys
root=Path(sys.argv[1])
a,b=[json.loads((root/name/'record.json').read_text()) for name in 'ab']
for k in ('driver','build','weights','pair','jobs','env','binary','model'):
    if a[k]!=b[k]: raise ValueError(k)
count=int(sys.argv[2])
if len(a['blocks'])!=count or a['blocks'].keys()!=b['blocks'].keys():
    raise ValueError('unpaired')
for name,block in a['blocks'].items():
    for k,v in block.items():
        if k!='block_sha256' and b['blocks'][name][k]!=v: raise ValueError((name,k))
    file=name+'.rgba'
    if (root/'a'/file).read_bytes()!=(root/'b'/file).read_bytes(): raise ValueError(name)
print('PASS',a['model'],count,'paired clips x 8 frames.',18*count,'network calls. No GPU timing.')
PY
sha256sum -c arastirma/sade-v4/v3.sha256

