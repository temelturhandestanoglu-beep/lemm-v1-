from candidates import *
import json
lab=old.adv.l
def render(t):
    out=with_control(t)
    base=t[2]+t[3]
    names=['V3',*out]
    if not labels:labels.extend(names)
    assert labels==names
    z=np.stack([base,*out.values()])
    assert np.isfinite(z).all() and abs(z[1:]-base).max()<=2/255.+1e-10
    return z
def validate(t,y):
    np.testing.assert_array_equal(y[0],t[2]+t[3])
    np.testing.assert_allclose(y[1],old.batch(t)['balance'],rtol=0,atol=1e-12)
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
    first=json.loads((D.parent/'denge/evidence/stream.json').read_text())
    for k,v in avg.items():
        print(k,[round(z,6) for z in v])
        ref=[first['mean'][k][first['methods'].index(m)]for m in ('V3','balance')]
        np.testing.assert_allclose(v[:2],ref,rtol=0,atol=1e-12)
    (D/'evidence/continuous.json').write_text(json.dumps(dict(length=e.N,methods=labels,mean=avg,results=data),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':run()
