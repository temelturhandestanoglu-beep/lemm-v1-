"""Apply Omuz's unchanged decoder. Compare every repeated V3 and Shield measurement."""
import sys,json,hashlib,tempfile
from pathlib import Path
from functools import lru_cache
from series import groups
D=Path(__file__).resolve().parent
E=D/'evidence'
sys.path.insert(0,str(D.parent/'omuz'))
import records,results,moves
sys.path.pop(0)

@lru_cache(None)
def control(net):
    records.variants['ridge']=('lightequal','lightreserve','prism','shield')
    try: return records.decode('ridge',net,D.parent/'eksen/evidence')
    finally: del records.variants['ridge']

def compare(data,net,labels):
    a,h,k,p=data
    b,g,r,s=control(net)
    for name in labels:
        for new,old in zip((*a,h),(*b,g),strict=True):
            if new[name]!=old[name]:raise ValueError((net,name,'control mismatch'))
        for new,old in [(k,r),(p,s)]:
            for hz in (30,45,60,90):
                key=net,hz,name
                if new[key]!=old[key]:raise ValueError((key,'partition mismatch'))

def read(group,net,folder=E):
    data=records.decode(group,net,folder)
    compare(data,net,['V3','shield'] if group=='centre' else ['V3'])
    return data

def reject(group,net):
    path=E/(group+'-'+net+'.txt')
    lines=path.read_text().splitlines()
    corrupt=[lines[:-1],lines+lines[-1:]]
    last=groups[group][1].split()[-1]
    for start,index,bad in [('ILOCK 1',3,'1'),('KPART 30 V3',3,'-1'),('KPATH 45 '+last,3,'-1'),
                            ('IROW V3 spill',6,'1.3'),('AAGE flat walk60 V3',4,'nan'),
                            ('JROW 0 45 '+last,11,'nan'),('JDONE',1,'479')]:
        i=next(i for i,z in enumerate(lines) if z.startswith(start+' '))
        row=lines[i].split()
        assert row[index]!=bad
        row[index]=bad
        corrupt.append(lines[:i]+[' '.join(row)]+lines[i+1:])
    with tempfile.TemporaryDirectory() as temp:
        for case in corrupt:
            (Path(temp)/path.name).write_text('\n'.join(case)+'\n')
            try: read(group,net,temp)
            except (AssertionError,ValueError,KeyError,IndexError):continue
            raise ValueError('bad log accepted')
    return len(corrupt)

def replay(phases):
    assert __debug__ and phases and len(phases)==len(set(phases))
    records.variants={g:tuple(groups[g][1].split()) for g in phases}
    records.parsed=lru_cache(None)(read)
    scores=results.report()
    steps=moves.measure()
    out={}
    for g in phases:
        for net in records.nets:
            name=g+'-'+net+'.txt'
            out[name]=dict(hash=hashlib.sha256((E/name).read_bytes()).hexdigest(),negative=reject(g,net))
    assert list(scores['dark'])==['V3']+sum([list(t) for t in records.variants.values()],[])
    for method in scores['dark']:
        for key in ('dark','hue'):
            assert abs(sum(steps[key][method][k]['avg'] for k in ('growth','decay','flip'))-scores[key][method]['fluct']['avg'])<1e-10
        fields=[('dark','trail'),('dark','fluct'),('hue','trail'),('hue','fluct'),
                ('dark_walk','first6'),('dark_walk','temporal'),('light18','first6'),('flash5','age3')]
        print(method,*['%.5f/%d'%(scores[g][method][k]['avg'],scores[g][method][k]['V3']['worse']) for g,k in fields])
    return dict(files=out,scores=scores,steps=steps)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    data=replay(sys.argv[1:] or ['centre','fit','grad','mix'])
    if not sys.argv[1:]:
        (E/'motion.json').write_text(json.dumps(data,allow_nan=False,separators=(',',':'))+'\n')
