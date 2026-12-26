from streams import D,collect,np
from candidates import batch
import json,sys
sys.path.insert(0,str(D.parent/'isik'))
import long as lab
def render(t):
    return collect(t,labels)
def validate(t,y):
    np.testing.assert_array_equal(y[0],t[2]+t[3])
    for j,x in enumerate(batch((*t[:3],np.nan,*t[4:])).values(),1):np.testing.assert_array_equal(y[j],x)
labels=[]
def worker(pair):
    d=lab.e.stream(*pair)
    return d,labels
def run():
    e=lab.e
    e.N=4096
    e.prior.scene=lab.scene
    e.validate=validate
    e.all_methods=render
    import multiprocessing as mp
    pairs=[(op,phase) for op in lab.q.MODELS for phase in (0,1)]
    with mp.get_context("fork").Pool(4) as pool:
        rows=pool.map(worker,pairs)
    labels.extend(rows[0][1])
    assert all(v[1]==labels for v in rows)
    data={f'{op}/{ph}':r[0] for (op,ph),r in zip(pairs,rows,strict=True)}
    avg={k:np.mean([v[k]['rms'] for v in data.values()],axis=0).tolist() for k in next(iter(data.values()))}
    first=json.loads((D.parent/'yuvarlak/evidence/continuous.json').read_text())
    for k,v in avg.items():
        print(k,[round(z,6) for z in v])
        assert abs(v[0]-first['mean'][k][0])<1.e-12
    (D/'evidence/continuous.json').write_text(json.dumps(dict(length=e.N,methods=labels,mean=avg,results=data),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':run()
