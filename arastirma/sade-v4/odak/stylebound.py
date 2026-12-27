"""Style-wise lower bounds on phase 0 with fixed pooled RMS requirements. No test crops."""
from pathlib import Path
import json
import sys
import numpy as np
import calibration
import sensitivity
from tonalbound import projection
from tonalfit import GOAL
from summary import D, read, write, sha
from nullplan import T_INDICES

BASES={
    'total':[i for i in range(44) if i//2 not in T_INDICES],
    'common':[i for i in range(44) if i//2 not in T_INDICES or i%2],
    'full':list(range(44)),
}
STYLES=calibration.STYLES


def budgets(blocks):
    if blocks.shape!=(3,48,48):raise ValueError('Three style blocks required')
    # N1-Q and X-Q magnitudes are the only normalisers. Scale the Q floor with X-Q.
    rms=np.sqrt(np.array([[b[44,44],b[46,46],b[46,46]] for b in blocks]))
    if not (np.isfinite(rms)&(rms>0.)).all():raise ValueError('Nonpositive budget')
    ratio=rms/np.sqrt((rms*rms).mean(0))
    return {'equal':np.tile(GOAL,(3,1)),'relative':ratio*GOAL}


def measures(block,w):
    z=np.tile(np.r_[w,np.zeros(4)],(4,1))
    z[0,44]=z[1,46]=z[3,45]=-1.
    return np.sqrt(np.diag(z@block@z.T))


def inputs():
    return {**sensitivity.inputs(),**{p:sha(D/p) for p in
            ('stylebound.py','nullplan.py','evidence/sensitivity.json')}}


def collect(folder):
    pins=json.loads((D.parent/'koruma/pins.json').read_text())
    out=[]
    for style in STYLES:
        data=np.stack(calibration.read(folder,style,pins),1)/255.
        assert data.shape==(32*108*108,5,3)
        matrix=np.zeros((48,48))
        for i in range(0,len(data),32768):
            x,p,q,one,three=data[i:i+32768].transpose(1,0,2)
            features=sensitivity.design(x,p,q).reshape(-1,44)
            goals=np.stack([t.ravel() for t in (one-q,three-q,x-q,p-q)],1)
            u=np.column_stack((features,goals))
            matrix+=u.T@u
        out.append(matrix*(255.**2/(3*len(data))))
    return np.stack(out)


def solve(block,ids,limits):
    try:
        result=projection(block,ids,limits)
    except ValueError as exc:
        if str(exc)!='Alt sınır ile eşleşen uygun nokta bulunamadı':raise
        return dict(certified=False,reason=str(exc))
    w=np.zeros(44)
    w[ids]=result['weights']
    r=measures(block,w)
    np.testing.assert_allclose(r,result['rms'][1:]+result['rms'][:1],atol=1.e-9,rtol=0.)
    assert max(r[0]-limits[0],limits[1]-r[1],limits[2]-r[2])<1.e-8
    return dict(certified=True,rms=r.tolist(),dual=result['dual'],gap=result['dual_gap'],
                multipliers=result['multipliers'],weights=w.tolist())


def analyse(blocks):
    frozen=read('sensitivity')
    assert frozen['phase']==0 and frozen['tiles']==96
    pooled=blocks.mean(0)
    np.testing.assert_allclose(pooled,frozen['block'],atol=1.e-9,rtol=0.)
    result={}
    for space,ids in BASES.items():
        base=solve(pooled,ids,GOAL)
        assert base['certified']
        groups={k:measures(b,base['weights']).tolist()for k,b in zip(STYLES,blocks)}
        info=result[space]=dict(pooled=base,styles=groups)
        for key,levels in budgets(blocks).items():
            np.testing.assert_allclose(np.sqrt((levels**2).mean(0)),GOAL,atol=1.e-12,rtol=0.)
            fits={k:solve(b,ids,v) for k,b,v in zip(STYLES,blocks,levels)}
            item=info[key]=dict(limits=levels.tolist(),fits=fits)
            if all(r['certified'] for r in fits.values()):
                item['independent_rms']=np.sqrt(np.mean([np.square(r['rms'])for r in fits.values()],axis=0)).tolist()
    return result


def verify(doc):
    assert doc['phase']==0 and doc['inputs']==inputs() and doc['tiles']==96 and doc['styles']==list(STYLES)
    assert doc['order']==['N1','X','Q','N3'] and doc['bases']==BASES
    assert doc['results']==analyse(np.array(doc['blocks']))
    for k,r in doc['results'].items():
        print(k,'pooled',round(r['pooled']['rms'][3],5))
        for key in ('equal','relative'):
            print(key,[round(f['rms'][3],6) if f['certified'] else 'no certificate' for f in r[key]['fits'].values()],
                  r[key].get('independent_rms'))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        blocks=collect(Path(sys.argv[1]))
        out=dict(phase=0,tiles=96,styles=list(STYLES),order=['N1','X','Q','N3'],inputs=inputs(),
                 bases=BASES,blocks=blocks.tolist(),results=analyse(blocks))
        verify(out)
        write('stylebound',out)
    else:
        verify(read('stylebound'))
