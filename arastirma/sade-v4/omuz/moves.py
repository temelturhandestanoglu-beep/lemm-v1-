"""Break temporal absolute changes into exact, non-overlapping components."""
from statistics import mean
from results import report,load,D
import json,records
def measure():
    out={}
    for surface,regions in [('dark',records.breakdown()),('hue',records.hue()[1])]:
        rows=out[surface]={}
        for m in dict.fromkeys(k[-1] for k in regions):
            keys=sorted(tag for tag in regions if tag[-1]==m)
            assert len(keys)==8
            table=rows[m]={}
            for c in ('growth','decay','flip','cross','inner_growth','inner_decay','inner_flip',
                      'edge_growth','edge_decay','edge_flip','inner_part','edge_part'):
                x=[regions[k][c]for k in keys]
                ctrl=[regions[n,h,'V3'][c] for n,h,_ in keys]
                delta=[v-w for v,w in zip(x,ctrl)]
                table[c]=dict(avg=mean(x),worse=sum(z>1e-10 for z in delta),better=sum(z< -1e-10 for z in delta),
                       worst=max(delta),where=keys[delta.index(max(delta))][:2])
    return out
if __name__=='__main__':
    r=measure()
    (D/'evidence/moves.json').write_text(json.dumps(r,allow_nan=False,separators=(',',':'))+'\n')
    for key,data in r.items():
        for m,fields in data.items():
            print(key,m,*[f"{fields[k]['avg']:.5f}/{fields[k]['worse']}"for k in ('growth','decay','flip','cross')])
