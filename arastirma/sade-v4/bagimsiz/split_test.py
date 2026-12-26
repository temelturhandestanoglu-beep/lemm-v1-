"""One-factor CPU ablation. Disable the use of own prior data in one slot at a time."""
from pathlib import Path
import json
import directional as d
import candidates as c
D=Path(__file__).resolve().parent
def view(t):
    live=c.batch(t)['shield']
    # past=None makes past equal to the fresh contribution in pic(), so risk is zero.
    off=c.batch((*t[:6],None,*t[7:]))['shield']
    return dict(shield=live,slotA=off if t[4] else live,slotB=live if t[4] else off,never=off)
def run():
    ref=json.loads((D/'evidence/directional.json').read_text())
    d.q=d.load(D.parent/'koruma/quiet/quiet.py','dark_quiet')
    d.batch=view
    cases={};ni=ref['names'].index('shield')
    for op in d.q.MODELS:
        for phase in (0,1):
            for dx in (0.,.375):
                key=f'{op}/{phase}/{dx}'
                rows=cases[key]=d.pulse(op,phase,dx)
                for label,types in rows.items():
                    for kind,by in types.items():
                        for item,vec in by.items():
                            a=d.np.array(ref['cases'][key][label][kind][item])
                            d.np.testing.assert_array_equal(a[...,[0,ni]],d.np.array(vec)[...,:2])
    mean=d.combine([v for row in cases.values() for v in row.values()])
    colours={k:d.combine([row[k] for row in cases.values()]) for k in d.DELTAS}
    print(d.NAMES)
    for k,z in colours.items():print(k,d.np.round(z['raw']['old'],6))
    print('avg',d.np.round(mean['raw']['old'],6),d.np.round(mean['raw']['rms'],6))
    data=dict(names=d.NAMES,mean=mean,by_color=colours)
    (D/'evidence/split.json').write_text(json.dumps(data,allow_nan=False)+'\n')
if __name__=='__main__':run()
