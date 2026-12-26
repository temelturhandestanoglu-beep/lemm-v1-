"""New CPU-only dark wall stimuli. First test of the slot ablation on previously unmeasured RGB changes."""

import json
import directional as d
from split_test import view,D
def run():
    d.q=d.load(D.parent/'koruma/quiet/quiet.py','dark_quiet')
    d.batch=view
    # Rotations of R/G/B, low/high achromatic, two small opposing colours. No method-specific settings.
    old=list(d.DELTAS.values())
    d.DELTAS={'amber':(64,25,5),'aqua':(5,64,25),'violet':(25,5,64),
        'gold':(96,78,35),'teal':(35,96,78),'pink':(78,35,96),
        'dim':(18,18,18),'mid':(60,60,60),'high':(151,151,151),'dark':(-7,-7,-7),
        'green':(-4,8,-4),'purple':(4,-8,4)}
    assert not set(d.DELTAS.values())&set(old)
    cases={}
    for op in d.q.MODELS:
        for phase in (0,1):
            for dx in (-.5,.625):
                key=f'{op}/{phase}/{dx}'
                cases[key]=d.pulse(op,phase,dx)
    flat=[v for row in cases.values() for v in row.values()]
    assert len(flat)==96
    mean=d.combine(flat)
    colours={k:d.combine([row[k] for row in cases.values()]) for k in d.DELTAS}
    worse={}
    for k in ['old','overshoot','color','away','rms']:
        worse[k]=[sum(row['raw'][k][i]>row['raw'][k][0]+1.e-10 for row in flat) for i in range(len(d.NAMES))]
        print(k,d.np.round(mean['raw'][k],6),worse[k])
    data=dict(names=d.NAMES,mean=mean,by_color=colours,worse=worse,deltas=d.DELTAS)
    (D/'evidence/extra.json').write_text(json.dumps(data,allow_nan=False)+'\n')
if __name__=='__main__':run()
