"""İki alt koşul, yerel denetimler ve olaysız eşe göre yönlü kenar ölçüsü."""
import re,unittest
from types import FunctionType
import numpy as np
import centerline as capture
import centerstats as s
import test_earlycontrast as ec
from test_stillpair import compare_rows

# Aynı kontrol sütunları ve aynı 5 × 5 araması. Yöntemler ve koşul değişti.
check_capture=FunctionType(ec.check_capture.__code__,dict(vars(ec),s=s,capture=capture))
check_diffs=FunctionType(ec.check_diffs.__code__,dict(ec.check_diffs.__globals__,s=s))


def check_groups(row,early):
    levels,paths=row['levels'],row['paths']
    assert tuple(levels)==s.STATES and tuple(row['transitions'])==s.TAGS
    assert tuple(paths)==tuple(early['paths'])
    for groups,key,metrics,t in ((levels,'levels',s.CURRENT,6),(paths,'paths',s.STEPS,5)):
        for tag,v in groups.items():
            old=early[key][tag]
            assert v['count']==old['count'] and tuple(v['sums'])==metrics
            for metric,f in v['sums'].items():
                assert tuple(f)==s.NAMES
                for name,data in f.items():
                    assert len(data)==t and all(len(a)==2 for a in data)
                    assert all(type(z)is int and z>=0 for a in data for z in a)
                    assert not np.any((np.array(v['count'])==0)&(np.array(data)>0))
                    if name in s.NAMES[:3]:assert data==old['sums'][metric][name]
                    elif not set(s.ACTIVE).intersection(tag):assert data==f['plum']
        for i in range(t):
            assert sum(sum(v['count'][i])for v in groups.values())==row['n']
            for m in metrics:
                for method in s.NAMES:
                    assert sum(sum(v['sums'][m][method][i])for v in groups.values())==row['scores'][method]['all'][m][i]
    assert np.array_equal(row['by_slot'],np.sum([levels[x]['count']for x in s.ACTIVE],axis=0))
    assert row['active']==list(map(sum,row['by_slot']))
    for t,a in row['transitions'].items():
        cohorts=[v for p,v in paths.items()if ''.join('1'if k in s.ACTIVE else '0'for k in p)==t]
        for j in range(5):
            assert len(a['phases'])==2 and a['count'][j]==sum(z['count'][j]for z in a['phases'])
            for i,q in enumerate(a['phases']):
                assert sum(v['count'][j][i]for v in cohorts)==q['count'][j]
                for m in s.NAMES:
                    assert q['sse'][m][j]==sum(v['sums']['movement'][m][j][i]for v in cohorts)
            for m in s.NAMES:
                for kind in s.STEPS:
                    aggregate=sum(sum(v['sums'][kind][m][j])for v in cohorts)
                    assert aggregate==row['scores'][m]['transitions'][t][kind][j]


def check_edges(row,case):
    if case!='dark/walk30':
        assert row['edges']is None
        return
    assert set(row['edges'])=={'x','y'}
    for axis,edges in row['edges'].items():
        assert edges['pairs']=={'x':10458,'y':10740}[axis]
        groups=edges['groups']
        assert tuple(groups)==('early','late','mixed','outside')
        for j in range(6):
            assert edges['pairs']==sum(v['count'][j]for v in groups.values())
            for v in groups.values():
                count=v['count'][j]
                assert type(count)is int and count>=0
                assert tuple(v['stats'])==s.NAMES
                for method,totals in v['stats'].items():
                    d={k:z[j]for k,z in totals.items()}
                    assert all(type(z)is int and (z>=0 or k=='dot')for k,z in d.items())
                    if not count:assert not any(d.values())
                    assert d['dot']**2<=d['scene']*d['reference']
                    assert d['error']==d['scene']+d['reference']-2*d['dot']
                    assert 0<=d['lost']<=d['weaker']<=d['detail']<=count
                    assert d['weaker']+d['stronger']<=count
                    assert d['reversed']+d['lost']<=d['detail']
                    assert d['new']<=min(count-d['detail'],d['stronger'])
                    if method in s.METHODS:
                        for key in ('reference','detail'):assert totals[key]==v['stats']['plum'][key]
        for m in s.METHODS:
            assert groups['outside']['stats'][m]==groups['outside']['stats']['plum']


def check_row(row,previous,archive,early,rows,case):
    n=row['n']
    assert n==s.SIZES[case] and row['marker']==archive['marker']
    assert tuple(row['sha'])==tuple(row['means'])==tuple(row['scores'])==s.NAMES
    assert tuple(row['changes'])==s.METHODS[1:]
    compare_rows(case,row,rows)
    for k,h in row['sha'].items():
        assert re.fullmatch(r'[a-f0-9]{64}',h)
        score=row['scores'][k]
        assert row['means'][k]==s.old.means(score['all'],n)
        if k in s.NAMES[:3]:
            assert h==previous['sha'][k]==archive['sha'][k]
            assert score['all']==archive['scores'][k]['all'] and score['peak']==previous['peak'][k]
            continue
        c=row['changes'][k]
        assert c['outside']==c['control']==c['control_total']==0
        assert bool(sum(c['channels']))==(h!=row['sha']['plum'])
        assert c['scene_total']==c['residual_total']>=sum(c['channels'])
        assert len(c['by_slot'])==len(c['pixels'])==len(c['channels'])==6
        for i,slot in enumerate(c['by_slot']):
            assert sum(slot)==c['pixels'][i]<=c['channels'][i]<=3*sum(slot)
            assert tuple(c['parts'])==tuple(s.ACTIVE)
            assert np.array_equal(slot,np.sum([c['parts'][g][i]for g in s.ACTIVE],axis=0))
            for tag in s.ACTIVE:
                for a,b in zip(c['parts'][tag][i],row['levels'][tag]['count'][i],strict=True):assert 0<=a<=b
        a=list(map(float,rows[case,k,'AROW'].split()[4:]))
        for j,key in enumerate(('scene_total','control_total','residual_total'),16):
            assert abs(c[key]/(18*n)-a[j])<1.e-10
    for pair in ('V3/plum','aspen/plum'):
        for metric in ('worst','worst_step','worst_chroma'):
            for size in ('pixel','patch'):
                x=row['contrasts'][pair][metric][size]
                y=archive['contrasts'][pair][metric][size]
                for f in ('x','y','age','frame','slot','delta'):assert x[f]==y[f]
                for k in s.NAMES[:3]:assert x['scores'][k]==y['scores'][k]
    spots={k:dict(v,wall=[x in s.ACTIVE for x in v['states']])for k,v in row['spots'].items()}
    for v in spots.values():assert len(v['states'])==6 and set(v['states'])<=set(s.STATES)
    check_diffs(dict(row,wall=row['active'],spots=spots),case)
    for pair in row['contrasts'].values():
        for tag in ('worst','worst_chroma','worst_step'):
            patch=pair[tag]['patch']
            hist=patch['states']
            step=tag=='worst_step'
            group=row['paths'if step else 'levels']
            assert sum(hist.values())==25
            for key,count in hist.items():
                assert 0<count<=group[key]['count'][patch['age']-1-int(step)][patch['slot']]
            for j,v in enumerate(patch['active']):
                assert sum(n for p,n in hist.items()if p[j]in s.ACTIVE)==v
    check_groups(row,early)
    check_edges(row,case)


def verify(doc):
    check_capture(doc)
    assert doc['sources']['CENTERLINE-PLAN.md']==s.CENTER
    assert doc['sources']['evidence/earlycontrast.json']==s.EARLY
    prior=s.read('surface_orchard')
    archive=s.read('wallcontrast')
    early=s.read('earlycontrast')
    assert tuple(doc['records'])==tuple(n+'/'+c for n in s.NETS for c in s.CASES)
    assert tuple(doc['log'])==s.NETS
    for net,lines in doc['log'].items():
        assert len(lines)==48
        rows=s.rowmap(net,lines,prior)
        for case in s.CASES:
            key=net+'/'+case
            check_row(doc['records'][key],prior['records'][key],archive['records'][key],early['records'][key],rows,case)
    return True


class TestCenterStats(unittest.TestCase):
    def test_axes(self):
        xyz=np.array([[1,1,3],[2,1,3],[1,2,4],[2,2,3],[2,3,4]])
        self.assertEqual(np.stack(s.neighbours(xyz,'x')).tolist(),[[0],[1]])
        self.assertEqual(np.stack(s.neighbours(xyz,'y')).tolist(),[[1],[3]])

    def test_edge(self):
        y=np.zeros((2,4,2,3),np.uint8)
        y[0,0,0,0]=255
        y[1,0,1,0]=255
        y[1,1,1,1]=10
        y[0,2,1,1]=10
        y[:,3,1,2]=[5,7]
        d=s.edge_values(y,[0],[1])
        self.assertEqual(d['error'].ravel().tolist(),[260100,100,100,4])
        self.assertEqual(int(d['reversed'].sum()),1)
        self.assertEqual(int(d['weaker'].sum()),2)
        self.assertEqual(int(d['new'].sum()),1)
        self.assertEqual(int(d['lost'].sum()),1)

    def test_control(self):
        self.assertEqual(s.METHODS,capture.NAMES)
        self.assertEqual(s.ec.METHODS,('plum','fresh','other','whole'))
        self.assertEqual(s.wc.METHODS,('plum','plain','full','phase'))
        self.assertEqual(len(set(s.COMPARE)),14)

    def test_record(self):
        doc=s.read('centerstats')
        assert verify(doc)
        row=doc['records']['alt/dark/walk30']
        row['edges']['x']['groups']['early']['stats']['coupled']['dot'][0]+=1
        with self.assertRaises(AssertionError):check_edges(row,'dark/walk30')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
