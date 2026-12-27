"""Apply the frozen Centerline measurements to the observation-weight experiment."""
from types import FunctionType,SimpleNamespace
from pathlib import Path
import json,sys
import numpy as np
import centerstats as cs
import test_centerstats as tc
import pairweight as capture
from summary import D,read,write,sha

METHODS=capture.NAMES
NAMES=('V3','aspen',*METHODS)
COMPARE=tuple((a,b)for i,a in enumerate(NAMES)for b in NAMES[max(2,i+1):])
wc,old=cs.wc,cs.old


def sources():
    return {**cs.sources(),**capture.sources(),**{p:sha(D/p)for p in
        ('weightstats.py','test_weightstats.py','test_earlycontrast.py','evidence/centerstats.json')}}


def bind():
    env=dict(vars(cs),METHODS=METHODS,NAMES=NAMES,COMPARE=COMPARE,sources=sources)
    for key in ('changes_for','rowmap'):
        f=env[key]
        env[key]=FunctionType(f.__code__,dict(f.__globals__,NAMES=NAMES,METHODS=METHODS))
    env['analyse']=FunctionType(cs.analyse.__code__,env)
    state=SimpleNamespace(**env)
    tests=dict(vars(tc),s=state,capture=capture)
    for key in ('check_capture','check_diffs'):
        f=tests[key]
        tests[key]=FunctionType(f.__code__,dict(f.__globals__,s=state,capture=capture))
    for key in ('check_groups','check_edges','check_row','verify'):
        tests[key]=FunctionType(tests[key].__code__,tests)
    return env['analyse'],env['rowmap'],tests['verify']


analyse,rowmap,verify=bind()


def collect(before,after):
    prior=read('surface_orchard')
    archive=prior['capture']
    local=json.loads((after/'record.json').read_text())
    wc.check_files(before,archive)
    wc.check_files(after,local)
    assert local['sources']==capture.sources() and local['host']==sha(after/'surface')
    assert (after/'surface.cpp').read_text()==capture.harness((before/'surface.cpp').read_text())
    for name,text in capture.laws((before/'plum/v.comp').read_text()).items():
        assert (after/name/'v.comp').read_text()==text
    doc=dict(sources=sources(),capture=local,strength=3.,frames=cs.FRAMES,log={},records={})
    for net in cs.NETS:
        lines=(after/(net+'.txt')).read_text().splitlines()
        assert lines[0]==old.DEVICE and lines[-1]=='ADONE 384 frames 4 scenes 0 locked'
        assert not any('ERROR'in line for line in lines)
        rows=doc['log'][net]=[line for line in lines if line.startswith(old.TAGS)]
        assert len(rows)==48
        rowmap(net,rows,prior)
        previous=old.blocks(before/(net+'.bin'))
        new=wc.unpack(np.fromfile(after/(net+'.bin'),np.uint8))
        for (key,ref),(case,data)in zip(previous,new,strict=True):
            assert key==case
            tag=net+'/'+case
            rec=analyse(case,prior['records'][tag],ref,data)
            doc['records'][tag]=rec
            print(tag,{m:round(v['temporal'],6)for m,v in rec['means'].items()},flush=True)
    wc.check_files(before,archive)
    wc.check_files(after,local)
    return doc


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==3:
        d=collect(*map(Path,sys.argv[1:]))
        assert verify(d)
        write('weightstats',d)
    elif len(sys.argv)>1:raise SystemExit('Original and weighted captures required')
    assert verify(read('weightstats'))
