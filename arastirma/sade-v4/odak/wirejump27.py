"""Recompute colour-change counts by surface, first displacement parity and open age."""
import sys
from pathlib import Path
import numpy as np
import blind26 as b
from audit26 import save
from summary import read,D,sha
import phaseveilscore as s


def events(ref,test):
    def change(p):
        a=p[0].astype(np.int32)
        return np.abs(np.diff(a[...,::2]-a[...,1,None],axis=0)).max(-1)
    return (change(ref)==0)&(change(test)>1)


def report(root):
    data=read('rb26d_score')
    record=read('rb26d_record')
    sel=read('selection27')
    k=sel['name']
    assert data['files']==record['files'] and data['live']==['V3','pike','crest','filament']
    assert read('lantern27_method')[-1]==data['methods'][data['names'].index(k)]
    pinned=['wirejump27.py','test_wirejump27.py','blind26.py','phaseveilscore.py']
    pinned+=['evidence/'+v+'.json'for v in ('rb26d_score','rb26d_record','selection27','lantern27_method')]
    rows={}
    for net in ('base','alt'):
        path=root/(net+'.bin')
        assert sha(path)==record['files'][net]['trace']
        for case,batch in b.blocks(path,data['live']):
            v=batch[0]
            p=batch[data['live'].index(k)]
            row=data['records'][net+'/'+case]
            assert row['sha']['V3']==s.digest(v) and row['sha'][k]==s.digest(p)
            hit=events(v,p)
            assert hit.sum()==row['regressions'][k]['new']['scene_colour']
            masks=b.groups(case)
            assert np.all(sum(masks[h].astype(int)for h in ('flat','gaps','wire','blue','red'))==1)
            assert np.all(masks['even']!=masks['odd'])
            rows[net+'/'+case]={h:hit[:,masks[h]].sum(1).tolist()for h in ('flat','gaps','wire','blue','red','even','odd')}
    assert len(rows)==16
    total={h:np.array([r[h]for r in rows.values()]).sum(0).tolist()for h in next(iter(rows.values()))}
    return dict(sources={v:sha(D/v)for v in pinned},name=k,total=total,records=rows)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    z=report(Path(sys.argv[1]))
    print(z['total'])
    save(D/'evidence/wirejump27.json',z)
