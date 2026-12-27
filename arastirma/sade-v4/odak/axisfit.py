"""Durağan merkezde karşılıklı eksen farkları. Yalnız 96 eğitim bölgesinde ön tanı."""
import sys
import json
from pathlib import Path
import calibration as c
import numpy as np
from PIL import Image, __version__ as pillow
from bandbasis import features
from echomodel import limit
from nullplan import T_INDICES
from tonalbound import projection
from tonalfit import GOAL, SIGN, stats

D = c.D
FILE = D/'evidence/axisfit.json'
STYLES = c.STYLES
TARGETS = ('7.46','7.458')
COMMON = [j for j in range(44) if j//2 not in T_INDICES or j%2]
VARIES = [j for j,k in enumerate(COMMON) if k//2 in T_INDICES]+[34]
SPACES = {'common':32,'axis':35}
ORDER = ['N1','X','Q','N3']
PINS = ('axisfit.py','bandbasis.py','tonalbound.py','tonalfit.py','tonaltrain.py',
        'frontier.py','nullplan.py','echomodel.py','evidence/gradweights.json',
        'evidence/weights.json','evidence/sensitivity.json')


def inputs():
    return {**c.sources(),**{name:c.digest(D/name) for name in PINS}}


def response(l,r,u,d):
    return 2.*(l*r+u*d)/(l*l+r*r+u*u+d*d+72./255.**2)


def texture(pad):
    y = pad@np.array([.2126,.7152,.0722])
    z = y[:,1:-1,1:-1]
    return response(y[:,1:-1,:-2]-z,y[:,1:-1,2:]-z,y[:,:-2,1:-1]-z,y[:,2:,1:-1]-z)


def design(x,p,q,phi):
    s,t = q-x,(q-p)-(p-x)
    mat = [v for j,v in enumerate(features(x,s,t)) if j in COMMON]
    def grey(z):
        return np.broadcast_to(z.mean(-1,keepdims=True),x.shape)
    return np.stack([*mat,phi*s,grey(phi*s),grey(phi*t)],axis=-1)


def bank(folder):
    pins = json.loads((D.parent/'koruma/pins.json').read_text())
    assert c.SITES==[(i,j) for i in range(8) for j in range(16) if (2*i+j)%4==0]
    data,fields = [],[]
    for name in STYLES:
        panels = np.stack(c.read(folder,name,pins))/255.
        # X için bir piksellik çerçeve yine aynı eğitim karesinin 120×120 alanındadır.
        path = folder/f'witcher3_{name}_1pass.jpg'
        assert c.digest(path)==pins[path.name]
        with Image.open(path) as im:
            pad = np.stack([np.array(im.crop((120*j+5,192+120*i+5,120*j+115,192+120*i+115)))
                            for i,j in c.SITES])/255.
        np.testing.assert_array_equal(pad[:,1:-1,1:-1].reshape(-1,3),panels[0])
        data.append(panels)
        fields.append(texture(pad).reshape(-1,1))
    x,p,q,n1,n3 = np.concatenate(data,axis=1)
    phi = np.concatenate(fields)
    assert len(x)==1119744 and np.max(abs(phi))<1.
    mat = np.empty((len(x),3,35))
    for i in range(0,len(x),32768):
        sl = slice(i,i+32768)
        mat[sl] = design(x[sl],p[sl],q[sl],phi[sl])
    mat = mat.reshape(-1,35)
    samples = np.stack([v.ravel() for v in (x,q,n1,n3)])
    refs = np.stack([v.ravel() for v in (n1-q,n3-q,x-q,p-q)],axis=1)
    block = np.empty((39,39))
    block[:35,:35] = mat.T@mat
    block[:35,35:] = mat.T@refs
    block[35:,:35] = block[:35,35:].T
    block[35:,35:] = refs.T@refs
    block *= 255.**2/len(mat)
    return mat,samples,block,(x,p,q,phi)


def measure(y,samples):
    pieces = np.split(y,3)
    sets = np.split(samples,3,axis=1)
    return dict(pooled=stats(y,*samples).tolist(),**{
        k:stats(z,*a).tolist() for k,z,a in zip(STYLES,pieces,sets,strict=True)})


def slack(row,goal):
    return np.minimum.reduce([SIGN*(row[k]['pooled'][:3]-goal) for k in ('raw','final')])


def tighten(levels,margin):
    return levels+SIGN*np.where(margin<0.,-margin+.002,0.)


def fit(mat,samples,block,goal):
    q = samples[1]
    cache = {}
    def one(space,levels):
        key = space,tuple(levels)
        if key in cache:
            return cache[key]
        n = SPACES[space]
        sol = projection(block,list(range(n)),levels)
        w = np.rint(np.array(sol['weights'])*8192.)/8192.
        raw = mat[:,:n]@w
        final = limit(q,raw)
        assert np.all((0.<=q+final)&(q+final<=1.))
        row = dict(weights=w.tolist(),bound=sol['N3'],dual_gap=sol['dual_gap'],
                   raw=measure(q+raw,samples),final=measure(q+final,samples),
                   clipped=int(np.count_nonzero(raw!=final)))
        row['passed'] = bool(min(slack(row,goal))>=0.)
        cache[key] = row
        return row

    # İki çözüm de aynı hedefle başlar. Birinin payı yetmezse ikisini birlikte sıkılaştır.
    levels,paired = goal.copy(),[]
    for _ in range(6):
        rows = {k:one(k,levels) for k in SPACES}
        paired.append(dict(levels=levels.tolist(),**rows))
        margin = np.minimum.reduce([slack(row,goal) for row in rows.values()])
        if min(margin)>=0.:
            break
        levels = tighten(levels,margin)
    # İlk keşif denemesinde tonalfit her uzayın payını ayrı ayarlıyordu. Yalnız izleme için.
    legacy = {}
    for k in SPACES:
        levels = goal.copy()
        for _ in range(6):
            row = one(k,levels)
            if row['passed']:
                break
            levels = tighten(levels,slack(row,goal))
        legacy[k] = dict(levels=levels.tolist(),passed=row['passed'],final=row['final']['pooled'])
    return dict(paired=paired,independent=legacy)


def totals(delta):
    light = delta.mean(axis=1)
    opp = delta[:,(0,2)]-delta[:,1:2]
    return np.stack([(light*light).sum(0),.5*(opp*opp).sum((0,1)),abs(delta).max((0,1)),
                     (abs(delta).max(axis=1)>1.).sum(0)])


def perturb(mat,bankdata,weights):
    # Aynı merkezde X,Q ve komşular sabit. P'nin tek kanalına sığan her iki işareti de dene.
    x,p,q,phi = bankdata
    w = np.stack([np.pad(v,(0,35-len(v))) for v in weights],axis=1)
    count = 0
    moments = np.zeros((2,4,len(weights)))
    energy = 0.
    for i in range(0,len(x),16384):
        sl = slice(i,i+16384)
        a,b,z,f = x[sl],p[sl],q[sl],phi[sl]
        basis = mat.reshape(-1,3,35)[sl]
        base = (basis.reshape(-1,35)@w).reshape(len(b),3,-1)
        before = limit(z[:,:,None],base)
        for channel in range(3):
            for step in (-1.,1.):
                alt = b.copy()
                alt[:,channel] += step/255.
                ok = (alt[:,channel]>=0.)&(alt[:,channel]<=1.)
                new = design(a[ok],alt[ok],z[ok],f[ok])
                diff = new-basis[ok]
                fixed = [j for j in range(35) if j not in VARIES]
                assert not diff[:,:,fixed].any()
                assert not (diff[:,1:]-diff[:,:1]).any()
                np.testing.assert_allclose(diff[:,0,34]*255.,-2.*step*f[ok,0]/3.,rtol=0.,atol=1.e-12)
                d = diff[:,0,:]@w
                after = limit(z[ok,:,None],base[ok]+d[:,None,:])
                for j,delta in enumerate((np.broadcast_to(d[:,None,:],after.shape),after-before[ok])):
                    t = totals(delta*255.)
                    moments[j,2] = np.maximum(moments[j,2],t[2])
                    moments[j,[0,1,3]] += t[[0,1,3]]
                count += len(d)
                energy += (f[ok]**2).sum()
    def record(t):
        return dict(light_rms=float(np.sqrt(t[0]/count)),opponent_rms=float(np.sqrt(t[1]/count)),
                    max_rgb=float(t[2]),over_one=int(t[3]))
    return count,[dict(raw=record(moments[0,:,j]),final=record(moments[1,:,j]),
                       extra_light_rms=float(abs(w[34,j])*2.*np.sqrt(energy/count)/3.))
                  for j in range(len(weights))]


def run(folder):
    mat,samples,block,data = bank(folder)
    tests = {}
    rows = []
    for target in TARGETS:
        goal = np.array([float(target),*GOAL[1:]])
        tests[target] = fit(mat,samples,block,goal)
        last = tests[target]['paired'][-1]
        for k in SPACES:
            rows.append(last[k])
            print(target,k,last['levels'],last[k]['final']['pooled'],last[k]['passed'],flush=True)
    count,checks = perturb(mat,data,[r['weights'] for r in rows])
    for row,metrics in zip(rows,checks,strict=True):
        row['sensitivity'] = metrics
    return dict(phase=0,tiles=96,pixels=1119744,styles=list(STYLES),order=ORDER,
                inputs=inputs(),numpy=np.__version__,pillow=pillow,
                common_columns=COMMON,extra=['phi*s','mean(phi*s)','mean(phi*t)'],
                changes=count,block=block.tolist(),targets=tests)


def verify(doc):
    assert __debug__ and doc['inputs']==inputs()
    assert doc['phase']==0 and doc['tiles']==96 and doc['pixels']==1119744
    assert doc['styles']==list(STYLES) and doc['order']==ORDER
    assert doc['common_columns']==COMMON and len(COMMON)==32
    assert doc['extra']==['phi*s','mean(phi*s)','mean(phi*t)']
    assert tuple(doc['targets'])==TARGETS
    prior = json.loads((D/'evidence/sensitivity.json').read_text())
    assert prior['changes']==doc['changes']==6614692
    block = np.array(doc['block'])
    assert block.shape==(39,39) and np.isfinite(block).all()
    ids = COMMON+list(range(44,48))
    shared = list(range(32))+list(range(35,39))
    def close(x,y):
        np.testing.assert_allclose(x,y,rtol=0.,atol=1.e-9)
    close(block[np.ix_(shared,shared)],np.array(prior['block'])[np.ix_(ids,ids)])
    close(block,block.T)
    for target,test in doc['targets'].items():
        goal = np.array([float(target),14.03,1.94])
        levels = goal.copy()
        assert 1<=len(test['paired'])<=6
        for j,pair in enumerate(test['paired']):
            close(levels,pair['levels'])
            assert (SIGN*(levels-goal)>=0).all()
            for name,n in SPACES.items():
                row = pair[name]
                sol = projection(block,list(range(n)),levels)
                close(sol['N3'],row['bound'])
                close(sol['dual_gap'],row['dual_gap'])
                w = np.array(row['weights'])
                np.testing.assert_array_equal(w,np.rint(np.array(sol['weights'])*8192.)/8192.)
                coeff = np.tile(np.pad(w,(0,len(block)-n)),(4,1))
                coeff[0,-4] = coeff[1,-2] = coeff[3,-3] = -1.
                close(np.sqrt(np.diag(coeff@block@coeff.T)),row['raw']['pooled'])
                for mode in ('raw','final'):
                    by = np.array([row[mode][s] for s in STYLES])
                    assert by.shape==(3,4) and np.isfinite(by).all() and by.min()>=0.
                    close(np.sqrt((by**2).mean(0)),row[mode]['pooled'])
                assert row['passed']==bool(min(slack(row,goal))>=0.)
            assert pair['axis']['bound']<=pair['common']['bound']+1.e-9
            margin = np.minimum.reduce([slack(pair[k],goal) for k in SPACES])
            if j+1<len(test['paired']):
                assert min(margin)<0.
                levels = tighten(levels,margin)
            else:
                assert min(margin)>=0. or j==5
        for name in SPACES:
            check = pair[name]['sensitivity']
            assert check['raw']['opponent_rms']==0.
            assert (check['extra_light_rms']==0.)==(name=='common')
            for stage in ('raw','final'):
                r = check[stage]
                assert 0<=r['over_one']<=doc['changes']
                assert 0.<=r['light_rms']<=r['max_rgb'] and 0.<=r['opponent_rms']<=2*r['max_rgb']
                assert (r['max_rgb']>1.)==(r['over_one']>0)
    return True


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Doğrulama için assert açık olmalı')
    if len(sys.argv)>1:
        result = run(Path(sys.argv[1]))
        verify(result)
        FILE.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    verify(json.loads(FILE.read_text()))
