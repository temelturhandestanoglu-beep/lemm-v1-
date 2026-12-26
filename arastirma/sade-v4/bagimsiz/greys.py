"""CPU-only follow-up. A centred subtraction avoids artificial chroma caused by averaging three equal values."""
import json
import boundary,candidates
from pathlib import Path
D=Path(__file__).resolve().parent
def run():
    src=(D/'candidates.py').read_text()
    assert src.count('tint=base-grey(base)')==1
    # Subtract green first. In exact arithmetic (x - g) - mean(x - g) = x - mean(x).
    v=src.replace('tint=base-grey(base)','tint=base-base[...,1:2];tint=tint-grey(tint)')
    scope={}
    exec(compile(v,'centred_candidates.py','exec'),scope)
    bound=json.loads((D/'evidence/boundary.json').read_text())
    assert boundary.evaluate()==bound
    old=boundary.pic
    try:
        boundary.pic=scope['pic']
        fixed=boundary.evaluate()
    finally:boundary.pic=old
    for mode,r in fixed.items():
        for m in ('veil','shield','ray','quiet4'):
            assert r[m]['peak']==r[m]['peak8']==0.
            assert r['prism']==bound[mode]['prism']
    print('A only, rounded non-neutral centres before / after',bound['A']['shield']['tint'],fixed['A']['shield']['tint'])
    (D/'evidence/greys.json').write_text(json.dumps(fixed,allow_nan=False)+'\n')
if __name__=='__main__':run()
