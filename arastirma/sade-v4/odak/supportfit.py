"""Cross-fit the other pass and conditional variance. Only 96 phase-zero X/P/Q crops."""
from pathlib import Path
import sys
import numpy as np
import gapfit
from summary import D,sha,read,write

STYLES=gapfit.STYLES
IDENTITY=[1.]+[0.]*7
SETTINGS=('identity','learned')

def sources():
    return {**gapfit.sources(),**{k:sha(D/k)for k in ('supportfit.py','test_supportfit.py','SUPPORT-PLAN.md')}}

def design(x,f):
    return np.stack(list(gapfit.features(x,f,8)),-1)

def moments(x,f,h):
    z=np.column_stack([design(x,f).reshape(-1,8),h.ravel()])
    return z.T@z*(255.**2/len(z))

def solve(m):
    assert np.linalg.eigvalsh(m[:-1,:-1]).min()>1.e-10
    return np.rint(np.linalg.solve(m[:-1,:-1],m[:-1,-1])*8192.)/8192.

def error(m,w):
    v=np.r_[w,-1.]
    return float(np.sqrt(max(0.,v@m@v)))

def fold(blocks):
    assert tuple(blocks)==STYLES
    return {held:solve(np.mean([a for s,a in blocks.items() if s!=held],axis=0)).tolist()
            for held in ('all',*STYLES)}

def varblock(e,t):
    z=np.column_stack([np.ones(len(e)),e,t])
    return (z.T@z)/len(z)

def noise(m):
    # Fit y=a+b*E nonnegatively. Check both axes and the interior explicitly.
    options=[np.array([max(m[0,2]/m[0,0],0.),0.]),np.zeros(2)]
    if m[1,1]>0.:options.append(np.array([0.,max(m[1,2]/m[1,1],0.)]))
    if np.linalg.det(m[:2,:2])>0.:
        both=np.linalg.solve(m[:2,:2],m[:2,2])
        if np.all(both>=0.):options.append(both)
    return min(options,key=lambda v:error(m,v)).tolist()

def channel(z):return (z*z).mean(-1)*255.**2

def analyse(folder,slot):
    db={}
    for style in STYLES:
        x,p,q=gapfit.read(folder,style)
        assert x.shape==(32*108**2,3)
        a,b=p-x,q-p
        db[style]=(x,b,a) if slot else (x,a,b)
    grams={s:moments(*t)for s,t in db.items()}
    w=fold(grams)
    records={}
    for s,(x,f,h) in db.items():
        mat=design(x,f)
        r=records[s]={}
        for k,v in [('identity',IDENTITY),('learned',w['all']),('held',w[s])]:
            residual=mat@v-h
            tiles=channel(residual).reshape(32,-1).mean(1)
            gram=varblock(channel(f),channel(residual))
            r[k]=dict(tiles=tiles.tolist(),variance=gram.tolist(),rms=error(grams[s],v))
    var={k:noise(np.mean([records[s][k]['variance']for s in STYLES],axis=0)) for k in SETTINGS}
    return dict(weights=w,grams={s:m.tolist()for s,m in grams.items()},models=var,records=records)

def check(doc):
    assert doc['sources']==sources() and doc['phase']==0 and doc['tiles']==96
    assert doc['sites']==[list(z)for z in gapfit.SITES] and doc['styles']==list(STYLES)
    assert list(doc['slots'])==['0','1']
    for j,part in doc['slots'].items():
        grams={s:np.array(v)for s,v in part['grams'].items()}
        weights=fold(grams)
        assert part['weights']==weights
        for s,record in part['records'].items():
            assert tuple(record)==(*SETTINGS,'held')
            for k,v in [('identity',IDENTITY),('learned',weights['all']),('held',weights[s])]:
                sub=record[k]
                m=np.asarray(sub['variance'])
                assert m.shape==(3,3) and np.linalg.eigvalsh(m).min()>0.
                assert len(sub['tiles'])==32 and min(sub['tiles'])>=0.
                assert abs(np.mean(sub['tiles'])-m[0,2])<1.e-8
                val=error(grams[s],v)
                assert abs(val**2-m[0,2])<1.e-8 and sub['rms']==val
        for k in SETTINGS:
            pooled=np.mean([part['records'][s][k]['variance']for s in STYLES],axis=0)
            assert noise(pooled)==part['models'][k]
        print('slot',j,part['models'])
        for k in (*SETTINGS,'held'):
            z=np.array([part['records'][s][k]['tiles']for s in STYLES])
            base=np.array([part['records'][s]['identity']['tiles'] for s in STYLES])
            print(k,np.round(np.sqrt(z.mean(1)),6),round(np.sqrt(z.mean()),6),int((z>base).sum()))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=dict(phase=0,tiles=96,sites=[list(t)for t in gapfit.SITES],styles=list(STYLES),sources=sources(),
                 slots={str(j):analyse(Path(sys.argv[1]),j)for j in (0,1)})
        check(doc)
        write('supportfit',doc)
    else:check(read('supportfit'))
