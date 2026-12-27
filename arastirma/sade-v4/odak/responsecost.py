"""Compile the exact six new wall laws with the two original optimization modes."""
from pathlib import Path
import sys
import fastpair as f
import pairweight as pw
from summary import read,write,sha,D
NAMES=(*pw.c.NAMES[1:],*pw.NAMES[1:])


def sources():
    return {**pw.sources(),**f.input_hashes(),'responsecost.py':sha(D/'responsecost.py')}


def compile_all(path):
    assert sha(path)==f.CLEAN
    text=path.read_text()
    methods={**pw.c.laws(text),**pw.laws(text)}
    out=dict(sources=sources(),controls=read('cost-orchard'),records={})
    for key in NAMES:
        program=methods[key]
        assert program.count('imageLoad(')==text.count('imageLoad(')
        evidence=f.static_cost(text,program)
        out['records'][key]=dict(source=f.DIGEST(program.encode()),detail=evidence)
        print(key,evidence['full']['shared']['perf']['counts'],flush=True)
    return out


def verify(doc):
    assert doc['sources']==sources() and doc['controls']==read('cost-orchard')
    assert tuple(doc['records'])==NAMES
    for i,key in enumerate(NAMES):
        record=doc['records'][key]
        data=read('centerstats' if i<3 else 'weightstats')
        assert record['source']==data['capture']['generated'][key+'/v.comp']
        for mode in ('base','perf'):
            src=record['detail']['full']['original'][mode]
            dst=record['detail']['full']['shared'][mode]
            assert src['layout']==dst['layout']
            assert {**src['counts'],'sha256':src['sha256']}==doc['controls']['plum'][mode]
            for k in ('math','image_reads','image_writes','barriers'):
                assert type(dst['counts'][k])==int and dst['counts'][k]>0
    return True


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        data=compile_all(Path(sys.argv[1]))
        assert verify(data)
        write('responsecost',data)
    elif len(sys.argv)>1:raise SystemExit('Plum source required')
    assert verify(read('responsecost'))
