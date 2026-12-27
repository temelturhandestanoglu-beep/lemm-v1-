"""Separate same-frame error, interleaved input and readout corrections. Development data only."""
import hashlib,sys
import numpy as np
import loopshade as l
from summary import D,sha,read,write
G,V=l.G,l.V
ZONES=('all','body','hair','thin','flat','reveal','shadow','glare','home1','home2','halt','final','last','full_wrong')
PARTS=('same','pair','history')

def sources():
    return {**l.sources(),**{k:sha(D/k)for k in ('evidence/loopshade.json','PAIRERROR-PLAN.md','pairerror.py','test_pairerror.py')}}

def neutral(t):
    x,p,q,_,slot,_,_,trust,age,mv=t
    a,b=p-x,q-p
    quiet=(x,p,q,None,slot,a if slot else b,b if slot else a,np.ones_like(trust),np.zeros_like(age),mv)
    for v in quiet:
        if isinstance(v,np.ndarray):v.flags.writeable=False
    return quiet

def moments(a,b,c):
    sq=lambda u:np.mean(u,axis=(0,2))
    basis=(a,b-a,c-b)
    M=sq(c*c)
    dot=[sq(u*c)for u in basis]
    np.testing.assert_allclose(sum(dot),M,rtol=2.e-12,atol=1.e-11)
    return dict(n=len(a),mse=M.tolist(),part_mse=[sq(u*u).tolist()for u in basis],
                contribution=[q.tolist()for q in dot],stage_mse=[sq(u*u).tolist()for u in (a,b,c)])

def replay(terrain,op,phase,guide,models,ref):
    images,guides,_,_,info=terrain
    dig=hashlib.sha256()
    models.memo={}
    state=None
    base=[]
    prepare=l.R.F.C.prepare
    for i,(x,mv,trust) in enumerate(zip(images['event'],guides['event'][guide],info['trust'],strict=True)):
        slot=(i+phase)%2
        t,state,target=prepare(x,op,slot,mv,trust,state,models.q)
        current,_,goal=prepare(x,op,slot,mv,np.ones_like(trust),None,models.q)
        np.testing.assert_array_equal(goal,target)
        key,y=l.display(t,models,False)
        dig.update(key)
        a,b=[l.display(neutral(u),models,False)[1]for u in (current,t)]
        np.testing.assert_array_equal(b[:,:,0],y[:,:,0])
        base.append((a,b,y,target))
    a,b,c,goal=map(np.stack,zip(*base))
    assert dig.hexdigest()==ref['inputs']and V.digest((c,)).hex()==ref['outputs']
    assert V.digest((goal,)).hex()==ref['target']
    masks=l.masks(terrain,'event',guide)
    records={}
    for code in l.CODES:
        encode=lambda u:l.C.encode(u,code)
        target=encode(goal)[...,None,:]
        err=[encode(v)-target for v in (a,b,c)]
        late=[v-G.backward(v,guides['event']['exact'])for v in err]
        for tag in ZONES:
            for stat,v in [('rgb',err),('temporal',late)]:
                z=masks[tag] if stat=='rgb' else masks[tag]&masks['valid']
                if not z.any():continue
                row=moments(*(r[z]for r in v))
                np.testing.assert_allclose(np.sqrt(row['mse']),ref[code][tag][stat],atol=1.e-10,rtol=0.)
                records['/'.join((code,tag,stat))]=row
    return records

def pooled(cases):
    out={}
    for key in sorted(set().union(*(r.keys()for r in cases.values()))):
        rs=[r[key]for r in cases.values()if key in r]
        counts=[r['n']for r in rs]
        row=out[key]=dict(n=sum(counts),cases=len(rs))
        for fld in ('mse','part_mse','contribution','stage_mse'):
            row[fld]=np.average([r[fld]for r in rs],axis=0,weights=counts).tolist()
        row['worse']=(np.array([r['mse']for r in rs])**.5>np.array([r['mse'][0]for r in rs])[:,None]**.5+l.EPS).sum(0).tolist()
        np.testing.assert_allclose(np.sum(row['contribution'],0),row['mse'],rtol=2.e-12,atol=1.e-11)
    return out

def run(limit=None):
    old=read('loopshade')
    m=l.load()
    data={}
    for w,h in G.SIZES:
        for hz in G.RATES:
            terrain=G.layers(w,h,hz)
            for op in G.NETWORKS:
                for phase in G.PHASES:
                    for guide in G.GUIDES:
                        k=f'{w}x{h}/{hz}/{op}/{phase}/{guide}'
                        data[k]=replay(terrain,op,phase,guide,m,old['cases'][k])
                        if limit and len(data)==limit:return pooled(data)
            print(w,h,hz,len(data),flush=True)
    return dict(inputs=sources(),names=l.NAMES,parts=PARTS,cases=data,records=pooled(data))

def verify(doc):
    old=read('loopshade')
    assert doc['inputs']==sources()and doc['names']==old['names']==l.NAMES and tuple(doc['parts'])==PARTS
    assert list(doc['cases'])==list(old['cases'])and len(doc['cases'])==32
    assert doc['records']==pooled(doc['cases']) and len(doc['records'])==len(ZONES)*4
    for k,r in doc['cases'].items():
        for code in l.CODES:
            for tag in ZONES:
                row=old['cases'][k][code][tag]
                for stat,n in [('rgb','n'),('temporal','time_n')]:
                    key='/'.join((code,tag,stat))
                    assert (key in r)==bool(row[n])
                    if not row[n]:continue
                    q=r[key]
                    assert q['n']==row[n]and q['stage_mse'][0]==q['part_mse'][0]and q['mse']==q['stage_mse'][2]
                    assert q['part_mse'][2][0]==0.
                    np.testing.assert_allclose(np.sqrt(q['mse']),row[stat],rtol=0.,atol=1.e-10)
                    np.testing.assert_allclose(np.sum(q['contribution'],0),q['mse'],rtol=2.e-12,atol=1.e-11)
    return True

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if '--rerun'in sys.argv:write('pairerror',run())
    assert verify(read('pairerror'))
