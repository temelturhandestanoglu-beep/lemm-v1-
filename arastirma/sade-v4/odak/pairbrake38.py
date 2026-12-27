"""Replay a fixed Harbor group against V3 and a named, archived V4 program."""
from types import FunctionType
import sys
import numpy as np
import brakecheck37 as old
from summary import D,read,sha
from audit26 import save
b=old.b
require=b.require
PINS={'brakecheck37.py':'6e478a5c8535183861bfbbfc3432c8c808d4bf8f154cc9bef8ac060b3a019f07',
      'evidence/ballast37brake.json':'688f49fa557db761d044752649391400a8c0c811df3221d48411caa381f4b4c3'}

def opponent(x):
    a=x.astype(np.int32)
    return a[...,::2]-a[...,1:2]

def changed(a,h,mask):
    edges=np.zeros_like(a[0,...,0],dtype=bool)
    edges[1:]|=mask
    edges[:-1]|=mask
    colour=(opponent(a)!=opponent(h)).any(-1)
    raw=(a!=h).any(-1)
    return dict(anchors=int(edges.sum()),scene_touched=int((raw[0]&edges).sum()),
                clean_touched=int((raw[1]&edges).sum()),scene_hue=int((colour[0]&edges).sum()),
                clean_hue=int((colour[1]&edges).sum()))

def grab(data,g,names,prior):
    v3,h=data['V3'],data[prior]
    groups={'all_steps':np.ones_like(g['brake']),'braking':g['brake'],
            'dark_same':g['brake']&g['same']&g['dark']}
    output={k:{} for k in groups}
    for name in ('V3',prior,*names):
        a=data[name]
        cols,raw=b.columns(a,h,v3)
        vse,vraw=b.columns(a,v3,v3)
        for k,mask in groups.items():
            r=b.reduce(cols,raw,mask)
            v=b.reduce(vse,vraw,mask)
            shifts=changed(a,h,mask)
            require((shifts['scene_touched'],shifts['clean_touched'])==(r['event_changed'],r['control_changed']),name)
            require(r['n']==v['n'] and r['energy']==v['energy'] and r['scene_jump']==v['scene_jump'],name)
            output[k][name]={**r,**shifts,**{'v3_'+key:v[key]for key in ('gain','loss','better','worse')}}
    extrema={name:b.worst(g,b.columns(data[name],v3,v3)[0],groups['dark_same'],b.signals(data[name])['colour'])
             for name in names}
    return dict(groups=output,peaks=extrema)

def collect(tag,prior_tag,prior,root=b.ROOT):
    for f,h in {**old.PINS,**PINS}.items():require(sha(D/f)==h,f)
    require(all(len(t)==3 and t[:2].isdecimal() and t[2]=='a'for t in (tag,prior_tag)) and tag!=prior_tag,'case tag')
    def live(t):
        score=read('harbor'+t+'_score')
        require(score['live'][0]=='V3' and len(set(score['live']))==len(score['live'])==4,t)
        return score['live'][1:]
    require(prior in live(prior_tag),'reference')
    names=live(tag)
    keep={'28':('V3',),prior_tag:(prior,),tag:tuple(names)}
    bank=FunctionType(b.bank.__code__,dict(vars(b),KEEP=keep))
    data,source=bank((),root,None)
    cases=b.H.R.read(b.H.INPUT)['cases']
    rows={}
    for case in b.B.CASES:
        g=b.geometry(case,cases[case])
        for net in b.H.R.NETS:
            key=net+'/'+case
            rows[key]=grab(data[key],g,names,prior)
    records={k:rows[k] for k in b.CASES}
    totals={k:b.combine(records,b.CASES,k)for k in ('all_steps','braking','dark_same')}
    frozen=read('ballast37brake')['totals']['all']
    for group,r in totals.items():
        for k,entry in r.items():
            if k in frozen:
                for field in ('n','energy','scene_jump','control_jump','paired_jump','scene_stable','also_clean'):
                    require(entry[field]==frozen[group][k][field],(group,k,field))
            for ref,prefix in ((prior,''),('V3','v3_')):
                require(entry['energy']-r[ref]['energy']==entry[prefix+'loss']-entry[prefix+'gain'],k)
            require(entry['scene_jump']-r[prior]['scene_jump']==entry['scene_added']-entry['scene_gone'],k)
    return dict(tag=tag,reference=prior,names=names,strength=3.,source=source,
                scripts={k:sha(D/k) for k in ('pairbrake38.py','test_pairbrake38.py','brakecheck34.py',*PINS)},
                records=records,totals=totals)

if __name__=='__main__':
    if len(sys.argv)!=4 or not __debug__:raise SystemExit('group reference_group reference')
    out=collect(*sys.argv[1:])
    save(D/'evidence'/('pairbrake'+out['tag']+'.json'),out)
    for group,methods in out['totals'].items():
        for k,z in methods.items():
            print(group,k,*[z[f] for f in ('energy','scene_jump','scene_added','scene_gone','scene_hue','clean_hue')])
