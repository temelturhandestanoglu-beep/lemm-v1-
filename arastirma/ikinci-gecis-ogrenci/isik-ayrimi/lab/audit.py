"""Audit the exported records and frozen criteria with Python's standard library."""
import csv
from pathlib import Path
from summary import catalog,test,report,agg

def rows(file):
    with Path(file).open() as f:return list(csv.DictReader(f))

def main():
    s,d,dev=catalog()
    keys=range(40,48)
    assert report()==Path('TABLOLAR.md').read_text()
    assert len(s)==128 and len(d)==224 and len(dev)==120
    replay=rows('lab/vk/all.csv')
    assert len(replay)==260
    assert len({(v['source'],v['phase'],v['motion'],v['field']) for v in replay})==260
    for mode,n in [('exact',346030080),('ties',28835840)]:
        group=[v for v in replay if v['motion']==mode]
        assert sum(int(v['scalars']) for v in group)==n
        assert all(int(v['different'])==int(v['over_tolerance'])==0 for v in group)
    stress=rows('lab/stress.csv')
    for r in stress:
        if r['scene']!='all':continue
        for field in ['pixels','positive','tp','fp','light','light_fp']:
            assert int(r[field])==sum(int(v[field]) for v in stress if v['scene']!='all' and v['case']==r['case'])
        fixed=next(v for v in rows('lab/gap.csv') if v['gate']=='fixed' and v['case']==r['case'])
        assert all(r[f]==fixed[f] for f in r if f!='scene')
    for r in rows('lab/failures.csv'):
        k,ph,age=map(int,[r['scene'],r['phase'],r['age']])
        for key,m in [('old_pct','Sade'),('new_pct','Komsu')]:
            assert abs(float(r[key])-agg(dev if k<40 else s,m,f'twin_toward{age}',k,ph))<1e-7
        assert abs(float(r['new_pct'])-float(r['old_pct'])-float(r['added_pct'])+float(r['removed_pct']))<1e-7
    w=rows('lab/sensitivity.csv')
    for z in w:
        for key,m in [('sade','Sade'),('candidate','Komsu')]:
            assert abs(float(z[key])-agg(s,m,z['metric']))<1e-7
    for m in ('Komsu','CiftAkis'):
        checks,wins,extra=test(s,m,keys)
        print(m,checks,'wins',wins,'extra',extra)
    print('All consistency checks passed.')

if __name__=='__main__':main()
