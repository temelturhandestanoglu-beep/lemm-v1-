"""Keep local diagnostics and every cross-machine discrepancy, including rejected captures."""
import sys,math,json
from pathlib import Path
from summary import D,E,sha,read,write
import fitreturn as f
import returnflat as g
from gaptrace import invoke

def collect(tmp,base,small):
    logs={}
    kinds=('AAGE ','AROW ','AFIELDS ','ADONE ')+(('RROW ',)if small else ())
    generated={str(k.relative_to(tmp)):sha(k)for k in sorted(tmp.rglob('*'))if k.is_file()and k.suffix in ('.cpp','.inc','.comp','.spv')}
    for net in f.NETS:
        raw=(tmp/(net+'.txt')).read_text().splitlines()
        assert 'llvmpipe' in raw[0]and 'ERROR' not in '\n'.join(raw)
        logs[net]=[row for row in raw if row.startswith(kinds)]
    doc=dict(pins=(g if small else f).pins(),log=logs,generated=generated,frames=960 if small else 4320,
             binaries={k.name:sha(k)for k in sorted(base.glob('*.spv'))},
             raw={net:sha(tmp/(net+'.txt'))for net in f.NETS},
             device=raw[0],compiler=invoke('glslangValidator','--version').splitlines()[0])
    return doc

def local(a,b):
    assert a['frames']==4320 and b['frames']==960 and a['pins']==f.pins() and b['pins']==g.pins()
    assert a['binaries']==b['binaries'] and a['generated']['larch/v.comp']==f.CLEAN
    assert set(a['log'])==set(b['log'])==set(f.NETS)
    for k,v in a['generated'].items():assert b['generated'][k]==v
    r=f.decode(a['log'])
    for net,lines in b['log'].items():
        assert lines[-1]=='ADONE 480 frames 4 scenes 0 locked'
        for line in lines[:-1]:
            kind,*vals=line.split()
            if kind=='AFIELDS':
                fields=vals[3:]
                continue
            surface,event,n,*cells=vals
            key='/'.join((net,surface,event))
            row=r[n].setdefault(key,{})
            if kind=='RROW':
                assert 'reverse'not in row
                row['reverse']=list(map(float,cells))
            elif kind=='AAGE':
                assert len(cells)==6 and 'age1'not in row
                row.update({'age'+str(i):float(v)for i,v in enumerate(cells,1)})
            else:
                assert kind=='AROW'and 'pixels'not in row
                row.update(zip(fields,map(float,cells),strict=True))
    for n,group in r.items():
        assert len(group)==44 and group.keys()==r['V3'].keys()
        for key,z in group.items():
            if key.split('/')[1]in ('flat','tint'):
                assert z['reverse']and all(math.isfinite(v)for v in z['reverse'])
            assert all(math.isfinite(z[k])and z[k]>=0 for k in fields)
            assert abs(sum(z['age'+str(j)]for j in range(1,7))/6.-z['first6'])<1.e-10
            assert z['pixels']==r['V3'][key]['pixels']
    return r

def discrepancies(a,b):
    r=local(a,b)
    result={}
    for net in f.NETS:
        for tag,doc in [('main',a),('flat',b)]:
            kinds=('AROW ','AAGE ')+(('RROW ',)if tag=='flat'else ())
            def extract(log):
                items=[s.split()for s in log if s.startswith(kinds)and s.split()[3]in ('V3','larch')and
                    (s.split()[1]in ('flat','tint'))==(tag=='flat')]
                assert len(items)==(24 if tag=='flat'else 72)
                index={'/'.join(v[:4]):v[4:]for v in items}
                assert len(items)==len(index)
                return index
            old=extract((E/('grove-'+net+'.txt')).read_text().splitlines())
            got=extract(doc['log'][net])
            assert old.keys()==got.keys()
            diff={}
            for k,cells in old.items():
                if cells!=got[k]:
                    diff[k]=[[j,x,y,float(y)-float(x)]for j,(x,y) in enumerate(zip(cells,got[k],strict=True))if x!=y]
            key=net+'/'+tag
            result[key]=dict(n=len(old),changed=len(diff),changes=diff)
            print(key,len(diff),'/',len(old),'changed')
    return dict(local_only=True,compatible=all(not x['changed'] for x in result.values()),
        sources={k:sha(E/k)for k in ('grove-base.txt','grove-alt.txt','fitreturn.json','returnflat.json')},comparisons=result)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==4:
        base,main,extra=map(Path,sys.argv[1:])
        a,b=collect(main,base,False),collect(extra,base,True)
        local(a,b)
        write('fitreturn',a)
        write('returnflat',b)
        write('returnaudit',discrepancies(a,b))
    else:
        result=discrepancies(read('fitreturn'),read('returnflat'))
        assert result==read('returnaudit')
        if '--require-identical' in sys.argv and not result['compatible']:sys.exit('Reddedildi. Yerel denetimler GitHub kaydıyla birebir eşleşmedi.')
