from pathlib import Path
import sys,json
root=Path(__file__).resolve().parent.parent/'denge'
sys.path.insert(0,str(root))
import score
i,p,w,a=score.combine('center')
d=json.loads((root/'evidence/flicker.json').read_text())
sat=dict(zip(d['names'],d['mean']['sat']['three']['away']))
def bad(s,e,c):
    return [k for k,r in a['balance'].items() if k[1] in s and k[2] in e and r[c]>a['V3'][k][c]+1e-10]
light=bad(('dark','mid','colour'),score.light,'first6')
assert len(light)==8 and all(k[0]=='alt' for k in light)
assert len(bad(['dark'],score.walk,'away'))==2 and len(bad(['tint'],score.walk,'first6'))==4
print('sat',sat['V3'],sat['balance'],'light',light)
assert sat['balance']>sat['V3']
if '--require-clean' in sys.argv:assert sat['balance']<=sat['V3'] and not light
