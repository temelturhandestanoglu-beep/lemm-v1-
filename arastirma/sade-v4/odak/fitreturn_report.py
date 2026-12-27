"""Compare age and full error fields, including walk30/walk60 and the second flash onset."""
import statistics as st
import sys
import fitreturn as f
from summary import E,read

GROUPS={'Işık':('rise','fall','flash5'),'Hareket':('walk30','walk60'),
        **{k:(k,)for k in ('rise','fall','flash5','flash6','walk30','walk60')}}
FIELDS=('age1','age2','age3','first6','peak','chroma','temporal')

def checks(d):
    r=f.verify(d)
    for net,log in d['log'].items():
        def extract(rows):
            return sorted(s for s in rows if s.startswith(('AROW ','AAGE '))and s.split()[1] in ('dark','mid','colour')and s.split()[3]in ('V3','larch'))
        actual=extract(log)
        previous=extract((E/('grove-'+net+'.txt')).read_text().splitlines())
        assert len(previous)==len(actual)==72 and previous==actual
    return r

def table(r):
    rows=[]
    def fmt(x):return ('%.6f'%x).replace('.',',')
    for tag,events in GROUPS.items():
        keys=[k for k in r['larch'] if k.split('/')[-1]in events]
        assert len(keys)==len(events)*6
        for n in f.NAMES:
            avg=[fmt(st.mean(r[n][k][q]for k in keys))for q in FIELDS]
            diff=[r[n][k]['first6']-r['larch'][k]['first6'] for k in keys]
            wins=sum(a<0 for a in diff)
            losses=sum(a>0 for a in diff)
            v3=sum(r[n][k]['first6']>r['V3'][k]['first6']for k in keys)
            rows.append('| '+' | '.join([tag,n,*avg,str(wins),str(losses),str(v3)])+' |')
    return '\n'.join(rows)

def extremes(r):
    rows=[]
    for n in f.NAMES[2:]:
        for k in ('first6','age2','age3','temporal','peak'):
            pairs=[(r[n][key][k]-r['larch'][key][k],key)for key in r[n]]
            (best,a),(worst,b)=min(pairs),max(pairs)
            rows.append('| '+ ' | '.join((n,k,a,('%.6f'%best).replace('.',','),b,('%.6f'%worst).replace('.',',')))+' |')
    return '\n'.join(rows)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if '--local'in sys.argv:
        import returnaudit
        assert returnaudit.discrepancies(read('fitreturn'),read('returnflat'))==read('returnaudit')
        r=f.decode(read('fitreturn')['log'])
    else:r=checks(read('fitreturn'))
    print(table(r))
    print(extremes(r))
