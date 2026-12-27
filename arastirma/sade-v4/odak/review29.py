"""Reconcile per-pixel changes with Shuttle. Failures stay visible, including the historical area gate."""
import sys
from pathlib import Path
import numpy as np
import review28 as r
from summary import read,D,sha
from audit26 import save
from matrix26 import require
from progress28 import stat,KEYS,steps,total,deltas
from plait29 import NAMES as PL
from weft30 import NAMES as WE

METHODS={'plait29':PL[1:],'weft30':WE[1:]}
PATHS={'plait29':('cam29a','rb29a','fener29a'),'weft30':('cam30a','rb30a','fener30a')}

def partition(old,both,fwd,inv):
    require(old.shape==both.shape==fwd.shape==inv.shape)
    a,b=(np.any(x!=old,axis=-1)for x in (fwd,inv))
    require(not (a&b).any())
    require(np.array_equal(both,np.where(a[...,None],fwd,inv)))
    return [[int(y.sum())for y in x] for x in (a,b)]

def check_delta(v3,prior,new,old_count,new_count):
    z=r.pair(v3,prior,new)
    for amt,k in ((old_count,'gone'),(new_count,'added')):
        require(sum(z[k])+sum(z['both'])==amt)
    return z

def summarize(records,n):
    rows=list(records.values())
    values={k:stat(rows,n,k)for k in KEYS}
    loss=[t for t,v in records.items() if any(v['values'][n]['means'][k]>v['values']['V3']['means'][k]for k in KEYS)]
    data=dict(centres=sum(x['n'] for x in rows),means=values,steps=steps(rows,n),halo=total(rows,n,'halo'),loss=loss)
    if n not in ('V3','shuttle'):
        data['added'],data['gone']=deltas(rows,n,'shuttle')
        data['clean_delta']=sum(x['changes'][n]['shuttle']['clean_delta']for x in rows)
    return data

def report(root,name):
    names=METHODS[name]
    cam,rb,fen=PATHS[name]
    pins={k:sha(D/k)for k in ('review29.py','test_review29.py','review28.py','progress28.py','matrix26.py','assess27.py',
        'plaitraw29.py','plait29.py','weft30.py','wirejump27.py','phaseveilscore.py','rivetmatrix27.py')}
    def get(label):
        path='evidence/'+label+'.json'
        pins[path]=sha(D/path)
        return read(label)
    raw=name=='plait29'
    orchard=get('plaitraw29' if raw else name+'_old')
    src=(orchard if raw else get(name+'stats'))['capture']
    if raw:
        fail=get('reject29')
        require(fail['capture']==src)
        for tag,row in orchard['records'].items():
            for n in names:
                require(row['sha'][n]==fail['records'][tag]['sha'][n] and row['means'][n]==fail['records'][tag]['means'][n])
    cost=get(name+'cost')
    for n in names:require(cost['records'][n]['source']==src['generated'][n+'/v.comp'])
    oldsrc=get('shuttle28stats')['capture']
    ref=get('surface_orchard')
    prior=get('review28')
    require(prior['selected']=='shuttle')
    output={}
    for idx,(group,size)in enumerate(r.COUNTS.items()):
        folder=(name,cam+'/run',rb+'/run',fen+'/run')[idx]
        olddir,oldscore=r.RUNS['trial'][idx]
        prev=get(oldscore)
        doc=orchard if not idx else get((None,name+'_camera',rb+'_score',fen+'_score')[idx])
        base=get(('fix26_old','fix26_camera','scoreblind26','lantern27_score')[idx])
        if idx:
            label=(None,name,rb,fen)[idx]+'_record'
            rec=get(label)
            require(doc['record_sha256']==pins['evidence/'+label+'.json'])
            require(doc['strength']==3. and doc['live']==['V3',*names] and doc['files']==rec['files'])
            require([x for x in doc['methods'] if x['name']in doc['live']]==rec['methods'])
            for n in names:r.m.match(doc['methods'][doc['names'].index(n)],src['generated'])
            if group=='fringe':r.m.rb.verify(doc,base)
            if group=='light':r.light.verify(doc,base)
        require(len(doc['records'])==size and doc['records'].keys()==prev['records'].keys()==base['records'].keys())
        results={n:r.m.aggregate(doc['records'],n,base['records'])for n in names}
        rows={}
        for net in r.wr.NETS:
            streams=[r.decode(root,olddir,group,net,prev,prev if idx else oldsrc),
                     r.decode(root,folder,group,net,doc,doc if idx else src)]
            if not idx:streams.append(r.decode(root,'orchardsurface/tmpil6ayty9',group,net,ref,ref['capture']))
            for batch in zip(*streams,strict=True):
                tag=batch[0][0]
                require(all(tag==a[0] for a in batch)and tag not in rows)
                sh=batch[0][1]['shuttle']
                v3=batch[-1][1]['V3']
                new=batch[1][1]
                if idx:require(np.array_equal(batch[0][1]['V3'],v3))
                row=doc['records'][tag]
                item=rows[tag]={'n':row['n'],'values':{},'changes':{}}
                for n in ('V3','shuttle',*names):
                    a,x=(sh,prev['records'][tag]) if n=='shuttle'else (v3 if n=='V3'else new[n],row)
                    count=r.checked(n,a,x,v3)
                    item['values'][n]=dict(steps=count,halo=x['regressions'][n]['new']['halo'],means=x['means'][n])
                    if n in names:
                        z=check_delta(v3,sh,a,item['values']['shuttle']['steps'],count)
                        item['changes'][n]={'shuttle':z}
                    else:
                        before=prior['groups'][group]['records'][tag]['values'][n]
                        require(all(before[k]==v for k,v in item['values'][n].items()))
                if not raw:item['partition']=partition(sh,*(new[n]for n in names))
        require(rows.keys()==doc['records'].keys())
        output[group]=dict(records=rows,results=results)
        print(group,[steps(rows.values(),n)for n in ('shuttle',*names)],flush=True)
    flat={g+'/'+tag:row for g,z in output.items()for tag,row in z['records'].items()}
    require(len(flat)==44)
    totals={n:summarize(flat,n)for n in ('V3','shuttle',*names)}
    return dict(sources=pins,scope='development',original_transport_gate='failed' if raw else 'passed',
                strength=3.,groups=output,totals=totals)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    save(D/('evidence/'+sys.argv[2]+'_review.json'),report(Path(sys.argv[1]),sys.argv[2]))
