"""Finite differences of colour and brightness on the original phase 0 only."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.linalg import eigh
from tonalbound import projection
from tonalfit import GOAL,SIGN,stats
from echomodel import limit
from summary import D,sha,write,read
import bandbasis
import calibration

FILES=('sensitivity.py','bandbasis.py','tonalbound.py','tonalfit.py','echomodel.py',
       'frontier.py','evidence/bandfit.json')
LEVELS=(8,12,16,20,24,28,32,36,40,42,44)
MODES=('opponent','mixed')

def inputs():
    return {**calibration.sources(),**{f:sha(D/f)for f in FILES}}

def design(x,p,q):
    return np.stack(list(bandbasis.features(x,q-x,(q-p)-(p-x))),axis=-1)

def bank(folder):
    pins=json.loads((D.parent/'koruma/pins.json').read_text())
    data=np.concatenate([np.stack(calibration.read(folder,k,pins),1)for k in calibration.STYLES])/255.
    assert data.shape==(1119744,5,3)
    m=np.empty((len(data),3,44))
    moments=np.zeros((2,44,44))
    count=0
    for start in range(0,len(data),32768):
        stop=min(len(data),start+32768)
        x,p,q=data[start:stop,:3].transpose(1,0,2)
        z=design(x,p,q)
        m[start:stop]=z
        for channel in range(3):
            for step in (-1.,1.):
                u=p.copy()
                u[:,channel]+=step/255.
                good=(u[:,channel]>=0.)&(u[:,channel]<=1.)
                delta=(design(x[good],u[good],q[good])-z[good])*255.
                opp=(delta[:,(0,2)]-delta[:,1:2]).reshape(-1,44)
                light=delta.mean(1)
                moments[0]+=opp.T@opp*.5
                moments[1]+=light.T@light
                count+=len(delta)
    x,p,q,n1,n3=data.transpose(1,0,2)
    samples=np.stack([v.ravel()for v in (x,q,n1,n3)])
    mat=m.reshape(-1,44)
    goals=np.stack([a.ravel()for a in (n1-q,n3-q,x-q,p-q)],1)
    block=np.empty((48,48))
    scale=255.**2/len(mat)
    block[:44,:44]=(mat.T@mat)*scale
    block[:44,44:]=(mat.T@goals)*scale
    block[44:,:44]=block[:44,44:].T
    block[44:,44:]=(goals.T@goals)*scale
    return mat,samples,block,moments/count,count


def rotation(block,moments,mode):
    # Normalise by the current-frame energy. Preserve the complete null space
    # when only chromatic differences are penalised.
    k=moments[0]+(0. if mode=='opponent' else .25)*moments[1]
    e,b=eigh(k,block[:44,:44])
    assert e.min()>-1.e-9
    np.testing.assert_allclose(b.T@block[:44,:44]@b,np.eye(44),atol=1.e-9,rtol=0.)
    np.testing.assert_allclose(b.T@k@b,np.diag(e),atol=1.e-9,rtol=0.)
    return e,b


def fit(mat,samples,block,moments,b):
    x,q,one,three=samples
    k=b.shape[1]
    a=np.zeros((48,k+4))
    a[:44,:k]=b
    a[44:,k:]=np.eye(4)
    reduced=a.T@block@a
    hist=[]
    levels=GOAL.copy()
    for attempt in range(8):
        try:
            estimate=projection(reduced,list(range(k)),levels)
        except ValueError as exc:
            if str(exc)!='Alt sınır ile eşleşen uygun nokta bulunamadı':raise
            hist.append(dict(passed=False,reason=str(exc),levels=levels.tolist()))
            break
        w=np.rint((b@estimate['weights'])*8192.)/8192.
        delta=mat@w
        raw=stats(q+delta,*samples)
        final=stats(q+limit(q,delta),*samples)
        slack=np.minimum(SIGN*raw[:3],SIGN*final[:3])-SIGN*GOAL
        good=bool((slack>=0.).all())
        gain=np.sqrt(np.maximum(0.,w@moments@w))
        hist.append(dict(passed=good,raw=raw.tolist(),final=final.tolist(),sensitivity=gain.tolist(),
                         levels=levels.tolist(),bound=estimate['N3'],weights=w.tolist()))
        if good:break
        levels+=SIGN*np.where(slack<0.,-slack+.002,0.)
    return hist


def run(folder):
    mat,samples,block,moments,count=bank(folder)
    result={}
    print(count,'one-code differences',flush=True)
    for mode in MODES:
        e,b=rotation(block,moments,mode)
        null=int((e<1.e-10).sum())
        record=result[mode]=dict(spectrum=e.tolist(),null=null,fits={})
        print(mode,'null',null,flush=True)
        for j in sorted(set((*LEVELS,null))):
            if j<max(1,null) or (0<j<44 and e[j]-e[j-1]<1.e-10):continue
            seq=fit(mat,samples,block,moments,b[:,:j])
            record['fits'][str(j)]=seq
            item=seq[-1]
            print(mode,j,item['passed'],len(seq),np.round(item.get('final',[]),6),
                  np.round(item.get('sensitivity',[]),6),flush=True)
    return dict(phase=0,tiles=96,pixels=len(mat)//3,changes=count,order=['N1','X','Q','N3'],
                inputs=inputs(),block=block.tolist(),moments=moments.tolist(),modes=result)


def verify(data):
    assert data['phase']==0 and data['tiles']==96 and data['pixels']==1119744
    assert data['inputs']==inputs() and data['order']==['N1','X','Q','N3']
    assert 3*data['pixels']<=data['changes']<=6*data['pixels']
    block,moments=map(np.asarray,(data['block'],data['moments']))
    orig=read('bandfit')['trials']['free']['design'][-1]
    assert tuple(data['modes'])==MODES
    for mode,record in data['modes'].items():
        e,b=rotation(block,moments,mode)
        np.testing.assert_allclose(e,record['spectrum'],rtol=0.,atol=1.e-10)
        assert record['null']==int((e<1.e-10).sum())
        assert record['fits']['44'][-1]['weights']==orig['weights']
        for key,attempts in record['fits'].items():
            for row in attempts:
                assert np.all(SIGN*(np.array(row['levels'])-GOAL)>=0.)
                if 'reason' in row:
                    assert not row['passed']
                    continue
                w=np.array(row['weights'])
                assert len(w)==44
                v=np.tile(np.r_[w,np.zeros(4)],(4,1))
                v[0,-4]=v[1,-2]=v[3,-3]=-1.
                np.testing.assert_allclose(np.sqrt(np.diag(v@block@v.T)),row['raw'],atol=1.e-9,rtol=0.)
                np.testing.assert_allclose(w@moments@w,np.square(row['sensitivity']),atol=1.e-9,rtol=0.)
                assert row['passed']==all((SIGN*(np.array(row[k][:3])-GOAL)>=0.).all() for k in ('raw','final'))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('sensitivity',doc)
    verify(read('sensitivity'))
