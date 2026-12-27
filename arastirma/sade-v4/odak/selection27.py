"""Choose and bind one previously measured method before running Lantern."""
import math
from pathlib import Path
import matrix26 as m
import nextmatrix26 as x
import lanternrun27 as h
from summary import D,read,sha
from audit26 import save


def rank(d):
    m.require(list(d)==['orchard','camera','fringe'])
    losses=colour=halo=peak=0
    for r,n in zip(d.values(),(8,12,16),strict=True):
        rows=[r[z]['percent']for z in m.FIELDS]
        m.require(len(rows[0])==r['n']==n and rows[0].keys()==rows[1].keys()==rows[2].keys())
        for k in rows[0]:
            m.require(all(math.isfinite(t[k])for t in rows))
            losses+=int(any(t[k]>0 for t in rows))
        colour+=r['new']['scene_colour']
        halo+=r['new']['halo']
        peak=max(peak,r['worst_step']['pixel']['delta'])
    return losses,colour,halo,peak


def choose():
    files={k:sha(D/k)for k in ('SELECTION27.md','selection27.py','test_selection27.py',
                  'evidence/lantern27_input.json','evidence/blind26_method.json')}
    ranks={}
    methods={}
    for group in ('rb26b','rb26c','rb26d'):
        part=read(group+'_matrix')
        files['evidence/'+group+'_matrix.json']=sha(D/'evidence'/(group+'_matrix.json'))
        m.require(part==(x.collect(group)if group=='rb26d'else m.collect(group)))
        doc=read(group+'_score')
        for name in doc['live'][1:]:
            m.require(name not in ranks)
            ranks[name]=rank(part['results'][name])
            methods[name]=doc['methods'][doc['names'].index(name)]
    m.require(len(ranks)==12)
    winner=min(ranks,key=ranks.get)
    old=read('blind26_method')
    items=[*old,methods[winner]]
    actual=h.manifest([(r['name'],Path(r['directory']))for r in items],
                      {r['name']:Path(r['source'])for r in items})
    m.require(actual==items)
    target=D/'evidence/lantern27_method.json'
    if target.exists():m.require(h.read(target)==actual)
    else:h.R.write(target,actual)
    return dict(sources=files,rank=ranks,name=winner,manifest=sha(target))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    result=choose()
    save(D/'evidence/selection27.json',result)
    print(result['name'],result['manifest'],result['rank'])
