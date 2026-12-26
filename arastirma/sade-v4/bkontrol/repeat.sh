#!/usr/bin/env bash
# Numerical reproduction in a new folder. Not a driver or game benchmark.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
d=$(realpath "${1:?folder with nine pinned JPGs}")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work/bkontrol/evidence" "$work/koruma/quiet"
cp "$here/"*.py "$work/bkontrol/"
cp "$here/../koruma/"{settled.py,model.py,pins.json} "$work/koruma/"
cp "$here/../koruma/quiet/"{longtest.py,quiet.py} "$work/koruma/quiet/"
cd "$work/bkontrol"
for test in still anchor band nospill fit shared; do python3 -B "$test.py" "$d"; done
python3 -B boundary.py
probe() {
    python3 -B holdout.py --candidate "$1" --names "$2" --out "$3.json" --quiet ../koruma/quiet/quiet.py
}
probe ../koruma/model.py raw,both,blend previous
probe methods.py raw,blend,spatial,balanced holdout
probe mix.py raw,anchor,ac,hybrid mix-holdout
probe witness.py ac,hybrid,corrected,reduced,tuned,muted witness
probe shared.py single,shared,guarded fitted-holdout
python3 -B validate.py
for f in endurance later last; do python3 -B "$f.py"; done
python3 -B - "$here" <<'PY'
from pathlib import Path
import json,sys,math
src=Path(sys.argv[1])
def compare(x,y):
    if type(x)==list:
        for a,b in zip(x,y,strict=True):compare(a,b)
    elif type(x)==dict:
        assert x.keys()==y.keys()
        for k,v in x.items():compare(v,y[k])
    elif isinstance(x,(float,int)):assert math.isclose(x,y,abs_tol=1e-9,rel_tol=1e-8),(x,y)
    else:assert x==y
for f in sorted(Path('.').glob('*.json')):
    if (src/f).exists():
        compare(json.loads(f.read_text()),json.loads((src/f).read_text()))
        print('MATCH',f)
    else:print('generated, raw record stored in archive',f)
PY
