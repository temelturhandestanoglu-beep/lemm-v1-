"""Common costs of hits in paired RGB8 streams, with per-scene regression accounting."""
from pathlib import Path
import json,sys
import numpy as np
import phaseveilscore as s
import blockrisk25 as blocks
from summary import D,sha,read
from wallreader import checked,digest,stats
import rerun26 as runner
HISTORY=('surface_orchard','weightstats','transportstats','relay25stats','reach25stats')
CTRLS=('V3','variance','bridge','relay','cadence','witness')
KEYS=('mae','temporal','chroma','first','last3','rms')
assert tuple(blocks.ORDER)==HISTORY


def new(x,y):
    a,b=(np.diff(v[0].astype('i4'),axis=0) for v in (x,y))
    def count(a,b):
        keep=(a==0).all(-1)
        p=np.abs(b).max(-1)
        return [(keep&(p>t)).sum(1).tolist() for t in (1,0)]
    u,v=count(a,b)
    f=lambda z:z[...,::2]-z[...,1,None]
    p,q=count(f(a),f(b))
    return dict(step=u,step_any=v,colour=p,colour_any=q)


def pinned(files):
    return {k:sha(D/k)for k in files}


def first(paths,src,baseline,columns):
    current=read(baseline)
    assert current['strength']==3. and current['frames']==768
    docs=blocks.documents()
    result={}
    labels=CTRLS+tuple(columns)
    for net in ('base','alt'):
        samples=src/(net+'.bin')
        raw=checked(samples.read_bytes(),current['capture']['files'][net]['trace'])
        gen=blocks.wr.blocks(raw,1+len(columns))
        for (k,xyz,ref),(case,arms)in zip(blocks.checked(paths,docs,net),gen,strict=True):
            assert net+'/'+case==k
            before=current['records'][k]
            values={n:ref[n]for n in CTRLS}
            assert digest(arms[0].tobytes())==before['sha']['plum']
            for name,y in zip(columns,arms[1:],strict=True):
                assert digest(y.tobytes())==before['sha'][name]
                assert np.array_equal(arms[0][1],y[1])
                stats(y,before['scores'][name]['all'])
                values[name]=y
            assert tuple(values)==labels
            row=result[k]=s.analyse(xyz,values)
            row['stepcheck']={m:new(values['V3'],y)for m,y in values.items()}
            for m,z in row['stepcheck'].items():
                for key in ('step','colour'):
                    assert z[key]==row['jumps'][m]['scene'][key]['new']
                if m in columns:
                    assert row['means'][m]==before['means'][m]
            print(k,[sum(z['colour'])for z in row['stepcheck'].values()],flush=True)
    return dict(sources=pinned(['audit26.py','test_audit26.py','blockrisk25.py','phaseveilscore.py','evidence/'+baseline+'.json']),
                prior=blocks.RECORDS,methods=labels,records=result)


def camera(original,run,extra):
    doc=s.R.read(run/'score.json')
    assert doc['previous']==runner.PINS and doc['sources']==runner.sources()
    assert doc['purpose']=='development' and doc['strength']==3.
    assert doc['manifest_sha256']==sha(run/'manifest.json')
    methods=doc['names']
    for row in doc['methods']:
        k=row['name']
        if k not in extra:continue
        g=read(extra[k])['capture']['generated']
        assert g[k+'/v.comp']==row['source_sha256']
        assert all(g[k+'/'+x]==h for x,h in row['spv_sha256'].items())
    assert set(extra)==set(doc['live'][1:])
    assert doc['frames']==len(doc['live'])*288
    out={}
    for net in ('base','alt'):
        old=original/(net+'.bin')
        now=run/(net+'.bin')
        assert sha(old)==doc['cached_files'][net]['trace'] and sha(now)==doc['files'][net]['trace']
        for (k,u),(case,v)in zip(s.P.blocks(old,runner.PRIOR),s.P.blocks(now,doc['live']),strict=True):
            assert k==case and np.array_equal(u[0],v[0])
            tag=net+'/'+k
            row=doc['records'][tag]
            q=out[tag]={}
            for n,pair in zip(methods,(*u,*v[1:]),strict=True):
                assert s.digest(pair)==row['sha'][n]
                stats(pair,row['scores'][n]['all'])
                z=q[n]=new(u[0],pair)
                for metric in ('step','colour'):assert z[metric]==row['jumps'][n]['scene'][metric]['new']
    return out


def save(path,data):
    buf=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n'
    if path.exists():assert path.read_text()==buf
    else:
        with path.open('x')as f:f.write(buf)
    print(path.name,sha(path),flush=True)


def run(args):
    kind,name,*paths=args
    if kind=='old':
        assert len(paths)==6
        first5=list(map(Path,paths[:5]))
        cols=tuple(read(name+'stats')['records']['base/flat/walk30']['means'])[3:]
        val=first(first5,Path(paths[5]),name+'stats',cols)
    else:
        assert kind=='veil'and len(paths)==2
        extra=dict.fromkeys(tuple(read(name+'stats')['records']['base/flat/walk30']['means'])[3:],name+'stats')
        extra.update(cadence='reach25stats')
        val=camera(Path(paths[0]),Path(paths[1]),extra)
    save(D/'evidence'/(name+'_'+kind+'.json'),val)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(sys.argv[1:])
