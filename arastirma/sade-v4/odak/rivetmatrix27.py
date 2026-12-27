"""Bind development comparisons to the frozen Filament peer, independent of Lantern."""
from types import FunctionType
import math
from summary import D,read,sha
from audit26 import save
import rivet27
import matrix26 as m
import nextmatrix26 as prior

names=rivet27.NAMES[1:]


def better(left,right):
    d={}
    for z in m.FIELDS:
        a,b=left[z],right[z]
        if not (math.isfinite(a) and math.isfinite(b)):raise ValueError('non finite')
        d[z]=int(a>b)-int(a<b)
    return d


def run():
    fn=FunctionType(m.collect.__code__,dict(vars(m),SERIES={'rb27a':{'rivet27':names}}))
    new=fn('rb27a')
    old=prior.collect('rb26d')
    m.require(read('rb26d_matrix')==old)
    for k in ('rivetmatrix27.py','test_rivetmatrix27.py','evidence/selection27.json','evidence/rb26d_matrix.json'):
        new['sources'][k]=sha(D/k)
    ref=read('selection27')['name']
    m.require(ref=='filament')
    new['results'][ref]=old['results'][ref]
    relative=new['changes']={}
    for group,left,right in (('orchard','rivet27_old','crest26_old'),('camera','rivet27_camera','crest26_camera'),
                            ('fringe','rb27a_score','rb26d_score')):
        a,b=read(left)['records'],read(right)['records']
        m.require(a.keys()==b.keys())
        relative[group]={}
        for tag,v in a.items():
            p=b[tag]
            m.require(v['sha']['V3']==p['sha']['V3']and v['n']==p['n'])
            each=relative[group][tag]={}
            for n in names:
                first,last=v['regressions'][n]['new'],p['regressions'][ref]['new']
                each[n]=dict(same=v['sha'][n]==p['sha'][ref],relative=better(v['means'][n],p['means'][ref]),
                             events={k:first[k]-last[k]for k in first})
    return new


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    save(D/'evidence/rb27a_matrix.json',run())
