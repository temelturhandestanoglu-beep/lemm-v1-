"""Additional unplanned localization check. Never used for selection or acceptance."""
from pathlib import Path
import json
import numpy as np
if __package__:
    from . import measure as m
else:
    import measure as m

def locate(archive, home, out):
    data=json.loads(archive.read_text())
    if data['aggregate'] is None:raise ValueError('Unpaired captures')
    rows=[]
    for r in data['rows']:
        def f(tag):
            p=home/r['level']/(str(r['frame'])+tag+'.rgba')
            if m.sha(p)!=r['sha256'][tag]:raise ValueError('capture SHA mismatch')
            s=2 if tag in 'TL' else 1
            rgb=np.fromfile(p,'u1').reshape(180*s,320*s,4)[::-1,:,:3]
            return m.floats(rgb).reshape(180,s,320,s,3).mean((1,3))
        x,y,n,t,l=map(f,'XYNTL')
        mask=(x==n).all(2)&(t==l).all(2)
        if not mask.any() or np.array_equal(y,x):raise ValueError('empty localization')
        metrics=dict(area=float(mask.mean()),r17_x=float(abs(y-x)[mask].mean()),
                     r17_t=float(abs(y-t)[mask].mean()),x_t=float(abs(x-t)[mask].mean()),
                     share=float(abs(y-x)[mask].sum()/abs(y-x).sum()))
        rows.append(dict(level=r['level'],play=r['play'],metrics=metrics))
    if len(rows)!=9:raise ValueError('nine paired frames required')
    avg={k:sum(r['metrics'][k] for r in rows)/9 for k in rows[0]['metrics']}
    with out.open('x') as f:json.dump(dict(post_hoc=True,source=m.sha(archive),rows=rows,mean=avg),f,indent=1)

if __name__=='__main__':
    with m.tempfile.TemporaryDirectory(dir=m.ROOT/'.work/lumen') as d:
        home=Path(d)
        m.build(home)
        m.collect(home)
        m.analyse(home,Path('new-lightgame.json'))
        locate(Path('new-lightgame.json'),home,Path('new-post.json'))
