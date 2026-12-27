"""Larch işaretlerinin ortak dağılımı. Renk koduna yazılmış ayrık sınıfları oku."""
from pathlib import Path
import json,sys
import numpy as np
import occupancy_capture as c
import occupancy_fine as fine
from summary import read,sha,D,E

FIELDS=('raw','colour','colour_delta')
ROLES=('scene','wall')
SURFACES=('dark','mid','colour')
EVENTS=('walk30','walk60','rise','fall','flash5','flash6')
SLICES={'light':('rise','fall','flash5'),'late_flash':('flash6',),'uncover':('walk30','walk60')}
STATES=('usable','invalid_gap0','partial','gap1')
TOTAL=int(np.prod(list(c.BIN.values())))
assert TOTAL<1<<24


def decode(words):
    z=np.asarray(words,dtype=np.int64)
    assert z.min()>=0 and z.max()<TOTAL
    result={}
    for key,n in reversed(c.BIN.items()):
        z,result[key]=np.divmod(z,n)
    assert not z.any()
    return result


def state(z):
    return np.where(z['usable'],0,np.where(z['gap']==0,1,np.where(z['gap']==5,3,2)))



def sparse(words):
    x,n=np.unique(words,return_counts=True)
    return np.column_stack((x,n)).tolist()


def pair(words):
    parts=[decode(t)for t in words]
    edges=[]
    for a,b in zip(parts,parts[1:]):
        assert np.all(a['slot']!=b['slot'])
        edges.append(np.bincount(4*state(a)+state(b),minlength=16).reshape(4,4).tolist())
    return dict(hist=[sparse(w)for w in words],transitions=edges)


def take(root,meta,detailed):
    result={}
    for net,item in meta['networks'].items():
        path=root/(net+'.bin')
        assert sha(path)==item['raw_sha256']
        a=np.fromfile(path,dtype=np.uint8)
        for case,n in item['sizes'].items():
            rgb,a=a[:n*36].reshape(2,6,n,3),a[n*36:]
            row=result[net+'/'+case]={}
            for side,role in enumerate(ROLES):
                if detailed:
                    row[role]=[{k:sparse(t[:,j])for j,k in enumerate(FIELDS)}for t in rgb[side]]
                else:
                    words=rgb[side].astype(np.int32)@np.array([1,256,65536],np.int32)
                    row[role]=pair(words)
        assert len(a)==0
    return result


def unpack(hist):
    ids,n=np.array(hist,np.int64).T
    assert (np.diff(ids)>0).all() and (n>0).all()
    return ids,n


def counts(hist):
    ids,n=unpack(hist)
    z=decode(ids)
    def total(mask):return int(n[mask].sum())
    def bins(v,size):return np.bincount(v,weights=n,minlength=size).astype(np.int64).tolist()
    valid=z['usable']==1
    open_age=valid&(z['age']<5)
    enabled=open_age&((z['aux']==0)|(z['aux']>=3))
    delta=z['colour_delta']>=3
    changed=z['motion']==1
    gap=z['gap']>0
    sum_hue=z['sum_colour']==1
    assert not (valid&gap).any()
    assert not (valid&(z['trust']==0)).any()
    assert not (changed&~enabled).any()
    assert not (sum_hue&~gap).any()
    dist={k:bins(z[k],b)for k,b in c.BIN.items()}
    return dict(n=int(n.sum()),state=bins(state(z),4),bins=dist,
                age_open=total(open_age),centre_open=total(enabled),
                unmeasured_open=total(open_age&(z['aux']==0)),
                delta_above1=total(delta),delta_usable=total(valid&delta),
                delta_open=total(enabled&delta),delta_motion=total(changed&delta),
                motion=total(changed),motion_unmeasured=total(changed&(z['aux']==0)),
                no_trust_gap0=total((z['trust']==0)&~gap),
                gap_colour=total(gap&(z['colour']>=3)),sum_colour=total(sum_hue))


def combine(parts):
    first=parts[0]
    if type(first)==dict:
        return {k:combine([item[k]for item in parts])for k in first}
    return np.sum(parts,axis=0).tolist()


def aggregate(doc):
    prior=read('gaptrace')['cases']
    cases=doc['cases']
    grouped={k:{role:[]for role in ROLES}for k in SLICES}
    for key,roles in cases.items():
        net,surface,event=key.split('/')
        n=doc['capture']['networks'][net]['sizes'][surface+'/'+event]
        which,=[k for k,events in SLICES.items()if event in events]
        assert (which=='light')==(key in prior)
        assert tuple(roles)==ROLES
        for j,(role,row) in enumerate(roles.items()):
            hist=row['hist']
            assert len(hist)==6 and len(row['transitions'])==5
            scores=[counts(h)for h in hist]
            for age,q in enumerate(scores):
                assert q['n']==n
                flags=[q['bins']['gap'][5],q['bins']['gap'][0],q['bins']['usable'][1]]
                if which=='light':
                    assert flags==prior[key]['flags'][age][3*j:3*j+3],(key,role,age,flags)
                if age:
                    mat=np.asarray(row['transitions'][age-1])
                    assert mat.shape==(4,4) and np.all(mat>=0)
                    assert mat.sum(1).tolist()==scores[age-1]['state']
                    assert mat.sum(0).tolist()==q['state']
                    assert q['bins']['slot']==scores[age-1]['bins']['slot'][::-1]
            grouped[which][role].append((scores,row['transitions']))
    out={}
    for key,roles in grouped.items():
        out[key]={}
        for role,rows in roles.items():
            out[key][role]=dict(ages=[combine([q[i]for q,t in rows])for i in range(6)],
                                transitions=combine([t for q,t in rows]))
    return out


def check_fine(doc):
    for key,roles in doc['fine_cases'].items():
        net,surface,event=key.split('/')
        n=doc['fine']['networks'][net]['sizes'][surface+'/'+event]
        assert tuple(roles)==ROLES
        for role,ages in roles.items():
            assert len(ages)==6
            for i,fields in enumerate(ages):
                assert tuple(fields)==FIELDS
                bins=counts(doc['cases'][key][role]['hist'][i])['bins']
                for k,hist in fields.items():
                    ids,size=unpack(hist)
                    assert ids[0]>=0 and ids[-1]<=255 and size.sum()==n
                    for j,edge in enumerate((0,2,4,12)):
                        exact=sum(bins[k][:j+1])
                        assert size[ids<edge].sum()<=exact<=size[ids<=edge].sum(),(key,role,i,k)


def verify(doc):
    assert doc['source']==sha(Path(__file__)) and doc['bins']==c.BIN
    assert doc['states']==list(STATES) and doc['strength']==3.
    main,extra=doc['capture'],doc['fine']
    assert main['inputs']==c.inputs() and extra['source']==sha(D/'occupancy_fine.py')
    assert (main['frames'],extra['frames'])==(1728,288)
    for field,meta,expected,body in (
        ('cases',main,tuple(s+'/'+e for s in SURFACES for e in EVENTS),c.harness()),
        ('fine_cases',extra,fine.CASES,fine.harness())):
        import hashlib
        assert meta['generated']['capture.cpp']==hashlib.sha256(body.encode()).hexdigest()
        assert meta['generated']['larch/trace.comp']==c.CLEAN
        assert tuple(meta['networks'])==c.NETS
        assert tuple(doc[field])==tuple(net+'/'+key for net in c.NETS for key in expected)
        for net,d in meta['networks'].items():
            assert 'llvmpipe' in d['device'] and d['device']==main['networks']['base']['device']
            assert tuple(d['sizes'])==expected
            for key,v in d['sizes'].items():
                assert v==main['networks']['base']['sizes'][key]
                assert v==(dict(walk30=11172,walk60=4746).get(key.split('/')[1],77044))
    for k,v in main['generated'].items():
        if k.startswith(('larch/','observation/')) or k in ('base.spv','alt.spv','stage.inc','lab.inc'):
            if k not in ('observation/trace.comp','observation/renodx_il_sade.spv','observation/renodx_il_sade_ga.spv'):
                assert extra['generated'][k]==v
    assert doc['summary']==aggregate(doc)
    check_fine(doc)
    return True


def run(roots):
    main,extra=[json.loads((p/'record.json').read_text())for p in roots]
    doc=dict(strength=3.,source=sha(Path(__file__)),bins=c.BIN,states=list(STATES),capture=main,
             cases=take(roots[0],main,False),fine=extra,fine_cases=take(roots[1],extra,True))
    doc['summary']=aggregate(doc)
    verify(doc)
    return doc


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler kapalı')
    if len(sys.argv)==3:
        doc=run(list(map(Path,sys.argv[1:])))
        (E/'occupancy.json').write_text(json.dumps(doc,allow_nan=False,separators=(',',':'))+'\n')
    else:
        assert len(sys.argv)==1
        verify(read('occupancy'))
    print('OK')
