"""Keep the Centerline metrics, add a byte check against Variance and its early-only support."""
from types import FunctionType,SimpleNamespace
from pathlib import Path
import sys
import numpy as np
import weightstats as w
import transport25
from summary import read,sha,D,write


def bind(capture):
    methods=capture.NAMES
    assert len(methods)==4 and methods[0]=='plum'
    names=('V3','aspen',*methods)
    compare=tuple((a,b)for i,a in enumerate(names)for b in names[max(2,i+1):])
    def sources():
        return {**w.sources(),**capture.sources(),**{k:sha(D/k)for k in
            ('transportstats.py','test_transportstats.py','evidence/weightstats.json')}}
    env=dict(vars(w),METHODS=methods,NAMES=names,COMPARE=compare,sources=sources,capture=capture)
    analyse,rowmap,check=FunctionType(w.bind.__code__,env)()
    collect_raw=FunctionType(w.collect.__code__,dict(env,analyse=analyse,rowmap=rowmap))
    def collect(old,weight,new):
        doc=collect_raw(old,new)
        previous=read('weightstats')
        w.wc.check_files(weight,previous['capture'])
        changed=doc['differences']={}
        for net in capture.NETS:
            def data(path):return w.wc.unpack(np.fromfile(path/(net+'.bin'),np.uint8))
            for (case,ref),(vk,v),(nk,m)in zip(w.old.blocks(old/(net+'.bin')),data(weight),data(new),strict=True):
                assert vk==case==nk
                tag=net+'/'+case
                base=v[-1]
                assert w.wc.digest(base)==previous['records'][tag]['sha']['variance']
                flags,_,_,wall=w.old.planes(ref[-1],w.old.coordinates(case))
                early,slot,_=w.cs.ec.groups(flags,wall)
                diff=changed[tag]={}
                for k,pair in zip(methods[1:],m[1:],strict=True):
                    delta=(base!=pair).any(-1)
                    both=delta[0]
                    diff[k]=dict(bare=int(delta[1].sum()),outside=int((both&~early).sum()),
                                 moved=w.wc.slots(both,slot),control=w.wc.digest(base))
        w.wc.check_files(weight,previous['capture'])
        return doc
    def verify(doc):
        assert check(doc)
        prior=read('weightstats')
        assert tuple(doc['differences'])==tuple(prior['records'])
        for tag,m in doc['differences'].items():
            q=doc['records'][tag]
            assert tuple(m)==methods[1:]
            for k,d in m.items():
                assert d['control']==prior['records'][tag]['sha']['variance']
                assert d['outside']==d['bare']==0
                a=np.array(d['moved'])
                assert a.shape==(6,2) and a.dtype.kind=='i'
                assert np.all((a>=0)&(a<=sum(np.array(q['levels'][j]['count']) for j in 'ZP')))
                assert bool(a.sum())==(d['control']!=q['sha'][k])
        return True
    return SimpleNamespace(collect=collect,verify=verify,names=names)


def main(capture,name):
    if not __debug__:raise RuntimeError('Assertions required')
    s=bind(capture)
    if len(sys.argv)==4:
        d=s.collect(*map(Path,sys.argv[1:]))
        assert s.verify(d)
        write(name,d)
    elif len(sys.argv)>1:raise SystemExit('Orchard, weight and new captures required')
    assert s.verify(read(name))


if __name__=='__main__':main(transport25,'transportstats')
