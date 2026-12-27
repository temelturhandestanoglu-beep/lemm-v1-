"""Repeat the rejected 5,280-frame diagnostic using the software device matched to CI."""
from pathlib import Path
import hashlib,sys
from summary import read,write,D,sha
import fitreturn as f,returnflat as g,fitreturn_report as rep,returnaudit as audit

TAGS={'main':'fitreturn','flat':'returnflat'}
DEVICE='Vulkan 1.4 llvmpipe (LLVM 20.1.2, 256 bits) type=4 maxPushConstantsSize=256'

def pins():
    return {k:sha(D/k) for k in ('fitmatched.py','test_fitmatched.py','returnaudit.py','fitreturn_report.py',
            'evidence/fitreturn.json','evidence/returnflat.json','evidence/returnaudit.json','evidence/lavastudy.json')}

def digest(doc):
    return {k:hashlib.sha256(('\n'.join(lines)+'\n').encode()).hexdigest() for k,lines in doc['log'].items()}

def collect(out,base,main,flat):
    data=dict(pins=pins(),local_only=True)
    for tag,tmp,exe in (('main',main,'runner'),('flat',flat,'extra')):
        source=read(TAGS[tag])
        assert source['binaries']=={k.name:sha(k)for k in base.glob('*.spv')}
        assert source['generated']=={str(k.relative_to(tmp)):sha(k)for k in tmp.rglob('*')if k.is_file()and k.suffix in ('.cpp','.inc','.comp','.spv')}
        logs,raw={},{}
        for net in f.NETS:
            path=out/(tag+'-'+net+'.txt')
            rows=path.read_text().splitlines()
            assert rows[0]==DEVICE and not any('ERROR'in row for row in rows)
            kinds=('AROW ','AAGE ','AFIELDS ','ADONE ')+(('RROW ',) if tag=='flat' else ())
            logs[net]=[row for row in rows if row.startswith(kinds)]
            raw[net]=sha(path)
        source.update(log=logs,device=DEVICE,raw=raw,exe=sha(tmp/exe))
        source.update(filtered=digest(source))
        data[tag]=source
    data['comparisons']=audit.discrepancies(data['main'],data['flat'])['comparisons']
    return data

def verify(d):
    assert d['local_only'] is True and d['pins']==pins()
    assert sum(c['changed']for c in read('returnaudit')['comparisons'].values())==57
    for key,file in TAGS.items():
        orig=read(file)
        fresh=d[key]
        for fld in ('pins','generated','binaries','frames','compiler'):assert fresh[fld]==orig[fld]
        assert fresh['device']==DEVICE and fresh['filtered']==digest(fresh)
        assert set(fresh['raw'])==set(f.NETS)
        assert all(len(x)==64 for x in [*fresh['raw'].values(),fresh['exe']])
    a,b=d['main'],d['flat']
    rep.checks(a)
    g.verify(b)
    report=audit.discrepancies(a,b)
    assert report['compatible'] and report['comparisons']==d['comparisons']
    assert sum(z['n']for z in d['comparisons'].values())==192
    return audit.local(a,b)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if sys.argv[1:2]==['--collect']:
        doc=collect(*[Path(k).resolve() for k in sys.argv[2:]])
        verify(doc)
        write('fitmatched',doc)
    doc=read('fitmatched')
    result=verify(doc)
    if sys.argv[1:2]==['--fresh']:
        base,clean=[Path(k).resolve() for k in sys.argv[2:]]
        for key,runner in [('main',f.run),('flat',g.run)]:
            actual=runner(base,clean)
            for field in ('generated','pins','binaries','frames','log'):assert actual[field]==doc[key][field]
    print(rep.table(f.decode(doc['main']['log'])))
    print(rep.extremes(result))
