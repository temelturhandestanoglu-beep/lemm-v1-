"""Recompute each candidate against both Shuttle and the fixed Pinion shader on identical addresses."""
from pathlib import Path
import argparse
import numpy as np
from summary import read,D,sha
import review31 as base
from matrix26 import require
from audit26 import save
from phaseveilscore import digest
from heddle32 import NAMES

def sources(name,suffix):
    return ((name,name+'_old'),('cam'+suffix+'/run',name+'_camera'),
              *( (s+suffix+'/run',s+suffix+'_score') for s in ('rb','fener','harbor')))

def compare(v3,pin,test,ref_sha,new_sha,ref,new):
    require(v3.shape==pin.shape==test.shape and len(v3)==2 and v3.shape[1]==6)
    require(digest(pin)==ref_sha and digest(test)==new_sha)
    delta=base.delta(pin,test)
    shift=base.u.check_delta(v3,pin,test,ref,new)
    require(shift['clean_delta']==delta['changed'][1])
    return dict(colour=shift,energy=delta)

def reduce_rows(rows,n):
    def stat(key,field):return sum(sum(row['changes'][n]['pinion'][key][field])for row in rows)
    count=lambda field:stat('colour',field)
    moved=lambda field:stat('energy',field)
    return dict(added=count('added'),gone=count('gone'),shared=count('both'),
                changed=[sum(row['changes'][n]['pinion']['energy']['changed'][j]for row in rows)for j in range(2)],
                lower=moved('lower'),higher=moved('higher'),less=moved('less'),more=moved('more'))

def report(root,name='heddle32',suffix='32a',names=NAMES[1:],include_camera=True):
    data=base.report(root,name,suffix,names,include_camera,('review32.py','test_review32.py'))
    def get(label):
        k='evidence/'+label+'.json'
        data['sources'][k]=sha(D/k)
        return read(label)
    known=get('pinion31_review')
    require(known['selected']=='pinion')
    first=get('pinion31stats')['capture']
    fresh=get(name+'stats')['capture']
    old=get('surface_orchard')
    original=sources('pinion31','31a')
    paths=sources(name,suffix)
    for idx,(group,g)in enumerate(data['groups'].items()):
        p0,f0=original[idx]
        p1,f1=paths[idx]
        before,current=get(f0),get(f1)
        for net in base.r.wr.NETS:
            streams=[base.get_stream(root,p0,group,net,before,before if idx else first),
                     base.get_stream(root,p1,group,net,current,current if idx else fresh)]
            if not idx:streams.append(base.r.decode(root,'orchardsurface/tmpil6ayty9',group,net,old,old['capture']))
            for batch in zip(*streams,strict=True):
                tag=batch[0][0]
                require(all(k==tag for k,_ in batch))
                item=g['records'][tag]
                v3=batch[-1][1]['V3']
                a,b=before['records'][tag],current['records'][tag]
                require(a['sha']['V3']==b['sha']['V3']==digest(v3))
                if idx:require(np.array_equal(batch[0][1]['V3'],v3))
                pin=batch[0][1]['pinion']
                frozen=known['groups'][group]['records'][tag]['values']['pinion']
                require(base.r.checked('pinion',pin,a,v3)==frozen['steps'])
                for n in names:
                    got=compare(v3,pin,batch[1][1][n],a['sha']['pinion'],b['sha'][n],frozen['steps'],item['values'][n]['steps'])
                    diff=sum(got['energy']['more'])-sum(got['energy']['less'])
                    require(diff==sum(b['scores'][n]['all']['movement'])-sum(a['scores']['pinion']['all']['movement']))
                    item['changes'][n]['pinion']=got
        g['against_pinion']={n:reduce_rows(list(g['records'].values()),n)for n in names}
    flat=[r for g in data['groups'].values()for r in g['records'].values()]
    data['against_pinion']={n:reduce_rows(flat,n)for n in names}
    prior=known['totals' if include_camera else 'original44']['pinion']
    for n,q in data['against_pinion'].items():
        full=data['totals' if include_camera else 'original44'][n]
        require(q['added']+q['shared']==full['steps'] and q['gone']+q['shared']==prior['steps'])
        require(q['changed'][1]==full['clean_delta'])
    # No new sealed-test selection is made here.
    for label in ('ranking','selected','source','shaders'):data.pop(label,None)
    return data

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--first44',action='store_true')
    opts=p.parse_args()
    out=report(opts.root,include_camera=not opts.first44)
    if not opts.first44:
        partial=read('heddle32_44')
        require(out['original44']==partial['original44'])
        for k,v in partial['groups'].items():require(out['groups'][k]==v)
    save(D/('evidence/heddle32_'+('44' if opts.first44 else 'review')+'.json'),out)
