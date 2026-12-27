"""Pin and compare one program per row on the opened four cohorts and camera run."""
from pathlib import Path
import argparse
import numpy as np
import review28 as r
import review29 as u
import harborrun29 as h
import lantern27
from matrix26 import require
from summary import D,sha,read
from audit26 import save
from harborphase30 import energy,PIN,RECORD
from pinion31 import NAMES
from progress28 import steps

CANDIDATES=NAMES[1:]
GROUPS=(*r.COUNTS,'harbor')
COUNTS=(*r.COUNTS.values(),8)
BASE=(*r.RUNS['trial'],('harbor28a/run','harbor28_score'))

def order(total,peak):
    return [len(total['loss']),total['steps'],total['halo'],peak]

def candidate(totals,groups,names):
    ranks={n:order(totals[n],max(g['results'][n]['worst_step']['pixel']['delta']
                                 for g in groups.values()))for n in names}
    return min(names,key=ranks.get),ranks

def spot(arr):
    return dict(error=(arr[0].astype('i4')-arr[1]).tolist(),step=energy(arr).tolist(),
                scene=arr[0].tolist(),clear=arr[1].tolist())

def delta(a,b):
    before,after=map(energy,(a,b))
    diff=after-before
    return dict(changed=np.any(a!=b,axis=-1).sum((1,2)).tolist(),
                lower=(diff<0).sum(1).tolist(),higher=(diff>0).sum(1).tolist(),
                less=np.maximum(-diff,0).sum(1).tolist(),more=np.maximum(diff,0).sum(1).tolist())

def get_stream(root,folder,group,net,doc,info):
    if group!='harbor':
        yield from r.decode(root,folder,group,net,doc,info)
        return
    path=root/folder/(net+'.bin')
    require(sha(path)==doc['files'][net]['trace'])
    names=doc.get('live',doc['names'])
    for case,arms in h.B.blocks(path,names):
        yield net+'/'+case,dict(zip(names,arms,strict=True))

def inspect_case(tag,batch,prev,current,names,shadow):
    require(all(key==tag for key,_ in batch))
    sh=batch[0][1]['shuttle']
    v3=batch[-1][1]['V3']
    live=batch[1][1]
    if len(batch)==2:require(np.array_equal(batch[0][1]['V3'],v3))
    before=prev['records'][tag]
    row=current['records'][tag]
    require(row['sha']['V3']==before['sha']['V3'] and row['n']==before['n']==v3.shape[2])
    item={'n':row['n'],'values':{},'changes':{}}
    if shadow:
        x,y,start=lantern27.coordinates('shadow/fps30').T
        i,=np.flatnonzero((x==229)&(y==146))
        require(start[i]==6)
        item['shadow']={'x':229,'y':146,'frames':list(range(6,12)),'trace':{}}
    for n in ('V3','shuttle',*names):
        a,rec=(sh,before)if n=='shuttle'else(v3 if n=='V3'else live[n],row)
        count=r.checked(n,a,rec,v3)
        item['values'][n]=dict(steps=count,halo=rec['regressions'][n]['new']['halo'],means=rec['means'][n])
        if shadow:item['shadow']['trace'][n]=spot(a[:,:,i])
        if n in names:
            z=u.check_delta(v3,sh,a,item['values']['shuttle']['steps'],count)
            change=delta(sh,a)
            require(change['changed'][1]==z['clean_delta'])
            diff=sum(change['more'])-sum(change['less'])
            require(diff==sum(rec['scores'][n]['all']['movement'])-sum(before['scores']['shuttle']['all']['movement']))
            item['changes'][n]={'shuttle':z,'energy':change}
    return item

def aggregate(groups,names):
    flat={g+'/'+k:a for g,v in groups.items()for k,a in v['records'].items()}
    return {n:u.summarize(flat,n)for n in ('V3','shuttle',*names)}

def report(root,name='pinion31',suffix='31a',names=CANDIDATES,include_camera=True,extra=()):
    pins={k:sha(D/k)for k in ('SELECT31.md','review31.py','test_review31.py','review29.py','review28.py',
        'matrix26.py','harborphase30.py','harborrun29.py','progress28.py','phaseveilscore.py','wirejump27.py',
        'assess27.py',name+'.py',*extra)}
    def get(label):
        path='evidence/'+label+'.json'
        pins[path]=sha(D/path)
        return read(label)
    stat=get(name+'stats')
    require(stat['strength']==3. and stat['frames']==768 and all(z['outside']==z['bare']==0
        for row in stat['differences'].values()for z in row.values()))
    src=stat['capture']
    oldsrc=get('shuttle28stats')['capture']
    base=get('surface_orchard')
    cost=get(name+'cost')
    for n in names:require(cost['records'][n]['source']==src['generated'][n+'/v.comp'])
    folders=(name,'cam'+suffix+'/run','rb'+suffix+'/run','fener'+suffix+'/run','harbor'+suffix+'/run')
    labels=(name+'_old',name+'_camera','rb'+suffix+'_score','fener'+suffix+'_score','harbor'+suffix+'_score')
    out={}
    for idx,group in enumerate(GROUPS):
        if not include_camera and group=='harbor':break
        olddir,prior=BASE[idx]
        prev=get(prior)
        current=get(labels[idx])
        rows=current['records']
        require(len(rows)==COUNTS[idx] and rows.keys()==prev['records'].keys())
        if idx==0:
            for tag,row in rows.items():
                for n in names:require(row['sha'][n]==stat['records'][tag]['sha'][n])
        else:
            label=(name if idx==1 else labels[idx][:-6])+'_record'
            rec=get(label)
            require(current['strength']==3. and current['record_sha256']==pins['evidence/'+label+'.json'])
            require(current['files']==rec['files'] and current['live']==['V3',*names])
            require([v for v in current['methods']if v['name']in current['live']]==rec['methods'])
            for n in names:r.m.match(current['methods'][current['names'].index(n)],src['generated'])
            if idx==2:r.m.rb.verify(current,get('scoreblind26'))
            if idx==3:r.light.verify(current,get('lantern27_score'))
            if idx==4:
                require(pins['evidence/harbor28_score.json']==PIN)
                h.verify(current,prev,RECORD,PIN)
        ref=get(('fix26_old','fix26_camera')[idx])['records'] if idx<2 else prev['records']
        # Echo is the common control used by the historical aggregate function.
        results={n:r.m.aggregate(rows,n,ref)for n in names}
        table={}
        for net in r.wr.NETS:
            streams=[get_stream(root,olddir,group,net,prev,prev if idx else oldsrc),
                     get_stream(root,folders[idx],group,net,current,current if idx else src)]
            if idx==0:streams.append(r.decode(root,'orchardsurface/tmpil6ayty9',group,net,base,base['capture']))
            for batch in zip(*streams,strict=True):
                tag=batch[0][0]
                require(tag not in table)
                table[tag]=inspect_case(tag,batch,prev,current,names,idx==3 and tag=='alt/shadow/fps30')
        require(table.keys()==rows.keys())
        out[group]=dict(records=table,results=results)
        print(group,[steps(table.values(),n)for n in ('shuttle',*names)],flush=True)
    partial={k:v for k,v in out.items()if k!='harbor'}
    result=dict(sources=pins,scope='development',strength=3.,groups=out,original44=aggregate(partial,names))
    if include_camera:
        totals=aggregate(out,names)
        choice,ranks=candidate(totals,out,names)
        result.update(totals=totals,ranking=ranks,selected=choice,
                source=src['generated'][choice+'/v.comp'],shaders={k:src['generated'][choice+'/'+k]for k in r.m.SHADERS})
    return result

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--first44',action='store_true')
    cmd=p.parse_args()
    dst='pinion31_44'if cmd.first44 else 'pinion31_review'
    doc=report(cmd.root,include_camera=not cmd.first44)
    if not cmd.first44 and (D/'evidence/pinion31_44.json').exists():
        before=read('pinion31_44')
        require(before['original44']==doc['original44'])
        for k,v in before['groups'].items():require(doc['groups'][k]==v)
    save(D/('evidence/'+dst+'.json'),doc)
