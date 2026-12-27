"""Current arm vs two predecessors at identical addresses, including regressions and overlap."""
import argparse
from pathlib import Path
import numpy as np
import review32 as r
import pawl33
from audit26 import save
from summary import read,sha,D
from matrix26 import require

FRAMES=('alt/cool_near/offset','alt/cool_near/jitter_offset')
POINTS=((200,117),(164,121))

def changes(v3,p,h,a):
    require(p.shape==a.shape==h.shape==v3.shape and p.ndim==4 and p.shape[:2]==(2,6))
    masks=[np.any(p!=b,axis=-1)for b in (h,a)]
    edges=[m[:,1:]|m[:,:-1] for m in masks]
    overlap=lambda pair:(pair[0]&pair[1]).sum((1,2)).tolist()
    v,base,prior,test=map(r.base.energy,(v3,p,h,a))
    gains=(test<prior)
    loss=(test>prior)
    return dict(overlap_rgb=overlap(masks),overlap_step=overlap(edges),
                gained=int(gains.sum()),lost=int(loss.sum()),saved=int((prior-test)[gains].sum()),
                spent=int((test-prior)[loss].sum()),worse=int((test>v).sum()),better=int((test<v).sum()),
                damage=int(np.maximum(test-v,0).sum()),new_loss=int(((test>v)&(base<=v)).sum()),
                repaired=int(((test<=v)&(base>v)).sum()))

def points(case,batch):
    coord=r.base.r.m.rb.B.coordinates(case.split('/',1)[1])
    out={}
    for x,y in POINTS:
        j,=np.flatnonzero((coord[:,0]==x)&(coord[:,1]==y))
        require(coord[j,2]==5)
        out[f'{x},{y}']={k:r.base.spot(a[:,:,j])for k,a in batch.items()}
    require(out['200,117']['pinion']['step'][0]==1445)
    return out

def total(rows):
    require(len(rows)>0)
    return {k:np.sum([row[k]for row in rows],axis=0).tolist()for k in rows[0]}

def report(root,full,name='pawl33',suffix='33a',names=pawl33.NAMES[1:],prevname='heddle32',prevsuffix='32a',prior='heddle'):
    data=r.report(root,name,suffix,names,include_camera=full)
    key='totals' if full else 'original44'
    data['sources'].update({k:sha(D/k)for k in ('review33.py','test_review33.py')})
    def get(label):
        k='evidence/'+label+'.json'
        data['sources'][k]=sha(D/k)
        return read(label)
    old=get('surface_orchard')
    params=(('pinion31','31a'),(prevname,prevsuffix),(name,suffix))
    prior_doc=get(prevname+('_review' if full else '_44'))
    require(prior_doc['strength']==3. and prior_doc[key]['V3']==data[key]['V3'])
    paths=[r.sources(*ab) for ab in params]
    caps=[get(n+'stats')['capture']for n,_ in params]
    for i,(group,g)in enumerate(data['groups'].items()):
        docs=[get(path[i][1])for path in paths]
        for net in r.base.r.wr.NETS:
            it=[r.base.get_stream(root,path[i][0],group,net,doc,doc if i else cap)
                for path,doc,cap in zip(paths,docs,caps,strict=True)]
            if not i:it.append(r.base.r.decode(root,'orchardsurface/tmpil6ayty9',group,net,old,old['capture']))
            for block in zip(*it,strict=True):
                tag=block[0][0]
                require(all(t==tag for t,_ in block))
                row=g['records'][tag]
                records=[doc['records'][tag]for doc in docs]
                v=block[-1][1]['V3']
                require(all(rec['sha']['V3']==r.digest(v)for rec in records))
                if i:require(all(np.array_equal(arms['V3'],v)for _,arms in block))
                batch={'V3':v}
                for k,j in [('pinion',0),(prior,1),*((n,2)for n in names)]:
                    a=block[j][1][k]
                    require(r.digest(a)==records[j]['sha'][k])
                    batch[k]=a
                if group=='fringe' and tag in FRAMES:row['spot33']=points(tag,batch)
                h=batch[prior]
                expected=prior_doc['groups'][group]['records'][tag]['values'][prior]
                require(r.base.r.checked(prior,h,records[1],v)==expected['steps'])
                for n in names:
                    q=changes(v,batch['pinion'],h,batch[n])
                    c=r.base.u.check_delta(v,h,batch[n],expected['steps'],row['values'][n]['steps'])
                    q.update(added=sum(c['added']),gone=sum(c['gone']),shared=sum(c['both']),clean=c['clean_delta'])
                    require(q['spent']-q['saved']==sum(records[2]['scores'][n]['all']['movement'])-
                            sum(records[1]['scores'][prior]['all']['movement']))
                    row['changes'][n][prior]=q
        g['against_'+prior]={n:total([row['changes'][n][prior]for row in g['records'].values()])for n in names}
    data['against_'+prior]={n:total([g['against_'+prior][n]for g in data['groups'].values()])for n in names}
    for n,q in data['against_'+prior].items():
        require(q['added']+q['shared']==data[key][n]['steps'] and q['gone']+q['shared']==prior_doc[key][prior]['steps'])
        require(q['worse']+q['better']<=5*data[key][n]['centres'])
    return data

def check(partial,data):
    require(partial['original44']==data['original44'])
    for k,g in partial['groups'].items():require(g==data['groups'][k])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--first44',action='store_true')
    opts=p.parse_args()
    out=report(opts.root,not opts.first44)
    if not opts.first44:check(read('pawl33_44'),out)
    save(D/('evidence/pawl33_'+('44' if opts.first44 else 'review')+'.json'),out)
