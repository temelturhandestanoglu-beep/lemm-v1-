"""Apply the prior immutable decoder and its checks to new runs. Compare all V3 and Shield rows."""
import sys, json, hashlib, tempfile
from pathlib import Path
from functools import lru_cache
from series import groups
D=Path(__file__).resolve().parent
E=D/'evidence'
O=D.parent/'omuz'
sys.path.insert(0,str(O))
import records as codec, results, moves
sys.path.pop(0)
codec.variants['ridge']=('lightequal','lightreserve','prism','shield')
original={n:codec.decode('ridge',n,D.parent/'eksen/evidence') for n in codec.nets}
codec.variants={name:tuple(s.split())for name,(_,s) in groups.items()}
def compare(data,net,names):
    a,h,k,p=data
    b,g,o,q=original[net]
    for m in names:
        for new,old in zip((*a,h),(*b,g),strict=True):
            assert new[m]==old[m],('control changed',m,net)
        for new,old in ((k,o),(p,q)):
            for rate in (30,45,60,90):assert new[net,rate,m]==old[net,rate,m]
@lru_cache(None)
def read(phase,net):
    raw=codec.decode(phase,net,E)
    compare(raw,net,['V3','shield'] if phase=='trace' else ['V3'])
    return raw
codec.parsed=read
def malformed():
    path=E/'trace-base.txt'
    src=path.read_text().splitlines()
    tests=[src[:-1],src+src[-1:]]
    for txt,n,x in [('RROW flat walk30 shield',4,'1'),('AAGE flat walk60 V3',4,'nan'),
          ('AROW colour rise V3',9,'0.99'),('IROW V3 spill',6,'1.3'),('ADONE',1,'2879'),
          ('KPART 30 V3',3,'-1'),('KPART 60 shield',8,'9999999'),('KPATH 45 common',2,'-1'),
          ('JPART 30 V3',3,'-1'),('JROW 0 45 shield',11,'nan'),('JDONE',1,'479'),
          ('JPATH 90 V3',4,'-1'),('JPATH 60 vector',6,'-4'),('ILOCK 2',3,'1')]:
        lines=src[:]
        i=next(j for j,v in enumerate(lines)if v.startswith(txt+' '))
        p=lines[i].split();assert p[n]!=x;p[n]=x;lines[i]=' '.join(p)
        tests.append(lines)
    with tempfile.TemporaryDirectory() as dest:
        for idx,case in enumerate(tests):
            (Path(dest)/path.name).write_text('\n'.join(case)+'\n')
            try:
                d=codec.decode('trace','base',dest)
                compare(d,'base',['V3','shield'])
            except (AssertionError,KeyError,ValueError,IndexError):pass
            else:raise AssertionError(('an invalid log was accepted',idx))
    return len(tests)
def compute():
    rows,parts=codec.gather(None)
    z=results.report()
    w=moves.measure()
    for g in ('dark','hue'):
        for m,d in w[g].items():
            assert abs(sum(d[k]['avg']for k in ('growth','decay','flip'))-z[g][m]['fluct']['avg'])<1e-10
    assert list(z['dark'])==['V3']+[m for _,s in groups.values()for m in s.split()]
    return z,w
if __name__=='__main__':
    if sys.argv[1:]:
        z=results.report(sys.argv[1:])
        for m in z['hue']:
            print(m,*['%.5f/%d'%(z[t][m][k]['avg'],z[t][m][k]['V3']['worse']) for t,k in [('dark','trail'),('dark','fluct'),('hue','trail'),('hue','fluct'),('dark_walk','first6'),('dark_walk','temporal'),('light18','first6'),('flash5','age3')]])
        if 'trace' in sys.argv:print(malformed(),'corruptions rejected')
    else:
        z,w=compute()
        print(malformed(),'corruptions rejected')
        for name,db in [('scores',z),('moves',w)]:
            (E/(name+'.json')).write_text(json.dumps(db,allow_nan=False,separators=(',',':'))+'\n')
        print('Validated',len(z['dark']),'methods')
