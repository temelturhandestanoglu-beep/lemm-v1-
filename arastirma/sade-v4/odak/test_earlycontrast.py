"""Doğruluk, dosya, pencere, güven ve yuva ayrımı denetimleri."""
from types import FunctionType
import re,unittest
import numpy as np
import earlycontrast as s
import earlycapture as capture
import test_wallcontrast as prior_test
from test_stillpair import compare_rows


check_diffs=FunctionType(prior_test.verify_contrasts.__code__,dict(vars(prior_test),s=s))


def check_capture(doc):
    base=s.read('surface_orchard')['capture']
    assert doc['frames']==s.FRAMES==768 and doc['strength']==3.
    pins=doc['sources']
    assert pins==s.sources() and pins['evidence/surface_orchard.json']==s.PRIOR
    assert pins['EARLYCONTRAST-PLAN.md']==s.PLAN and pins['evidence/wallcontrast.json']==s.WALL
    cap=doc['capture']
    assert cap['sources']==capture.sources() and cap['device']==base['device']
    assert cap['compiler']==base['compiler'] and set(cap['files'])==set(s.NETS)
    def is_sha(v):return re.fullmatch('[0-9a-f]{64}',v)
    assert is_sha(cap['host'])and all(is_sha(h)for h in cap['generated'].values())
    for files in cap['files'].values():
        assert set(files)=={'trace','log'}and all(is_sha(v)for v in files.values())
    src=base['generated']
    h=cap['generated']
    common={k for k in src if k.endswith('.inc')}|{m+'.spv'for m in s.NETS}
    shaders={k[5:]for k in src if k.startswith('plum/')}
    assert set(h)==common|{'surface.cpp'}|{m+'/'+k for m in s.METHODS for k in shaders}
    assert all(h[k]==src[k]for k in common)
    for name in shaders:
        assert h['plum/'+name]==src['plum/'+name]
        n=4 if name in ('v.comp','renodx_il_sade.spv','renodx_il_sade_ga.spv')else 1
        assert len({h[m+'/'+name]for m in s.METHODS})==n


def check_groups(row,prev,case):
    n=row['n']
    levels,paths=row['levels'],row['paths']
    assert tuple(levels)==s.STATES and tuple(row['transitions'])==s.TAGS
    assert all(len(k)==2 and set(k)<=set(s.STATES)for k in paths)
    assert all(sum(map(sum,v['count']))>0 for v in paths.values())
    for groups,metrics,t in ((levels,s.CURRENT,6),(paths,s.STEPS,5)):
        for v in groups.values():
            assert tuple(v['sums'])==metrics
            for m in metrics:
                assert tuple(v['sums'][m])==s.NAMES
                for data in (v['count'],*v['sums'][m].values()):
                    assert len(data)==t and all(len(a)==2 for a in data)
                    assert all(type(z)is int and z>=0 for a in data for z in a)
                    assert not np.any((np.array(v['count'])==0)&(np.array(data)>0))
        for i in range(t):
            assert sum(sum(v['count'][i])for v in groups.values())==n
            for m in metrics:
                for method in s.NAMES:
                    assert sum(sum(v['sums'][m][method][i])for v in groups.values())==row['scores'][method]['all'][m][i]
    assert row['early']==[e['eligible_zero']for e in prev['energy']]
    assert row['by_slot']==[[z['n']for z in e['slots_zero']]for e in prev['energy']]
    assert [sum(p) for p in levels['W']['count']]==prev['wall']
    empty=3888 if case=='dark/rise'else n
    assert list(map(sum,levels['Z']['count']))==[empty,0,0,0,0,0]
    assert sum(map(sum,levels['T']['count']))==(12292 if case=='dark/rise'else 0)
    for j in range(6):
        assert np.array_equal(row['by_slot'][j],np.add(levels['Z']['count'][j],levels['P']['count'][j]))
    for j in range(5):
        for u in (0,1):
            for k in s.STATES:
                for i in (0,1):
                    assert sum(v['count'][j][u]for pair,v in paths.items()if pair[i]==k)==levels[k]['count'][j+i][u if i else 1-u]
            for t,a in row['transitions'].items():
                cohorts=[v for p,v in paths.items()if ''.join('1'if k in 'ZP'else '0'for k in p)==t]
                q=a['phases'][u]
                assert sum(v['count'][j][u]for v in cohorts)==q['count'][j]
                assert a['count'][j]==sum(z['count'][j]for z in a['phases'])
                for m in s.NAMES:
                    assert q['sse'][m][j]==sum(v['sums']['movement'][m][j][u]for v in cohorts)
                    for kind in s.STEPS:
                        aggregate=sum(sum(v['sums'][kind][m][j])for v in cohorts)
                        assert aggregate==row['scores'][m]['transitions'][t][kind][j]


def check_row(row,previous,archive,rows,case):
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
            assert np.array_equal(slot,np.add(c['early']['Z'][i],c['early']['P'][i]))
            for tag in ('Z','P'):
                for a,b in zip(c['early'][tag][i],row['levels'][tag]['count'][i],strict=True):assert 0<=a<=b
        a=list(map(float,rows[case,k,'AROW'].split()[4:]))
        for j,key in enumerate(('scene_total','control_total','residual_total'),16):
            assert abs(c[key]/(18*n)-a[j])<1.e-10
    nonlinear=row['nonlinear']
    assert len(nonlinear['absolute'])==len(nonlinear['pixels'])==6
    assert 0<=nonlinear['peak']<=510
    for p,count,absolute in zip(nonlinear['pixels'],row['by_slot'],nonlinear['absolute'],strict=True):
        assert all(0<=i<=j for i,j in zip(p,count,strict=True))
        assert sum(p)<=absolute<=sum(p)*3*nonlinear['peak']
    for pair in ('V3/plum','aspen/plum'):
        for metric in ('worst','worst_step','worst_chroma'):
            for size in ('pixel','patch'):
                x=row['contrasts'][pair][metric][size]
                y=archive['contrasts'][pair][metric][size]
                for f in ('x','y','age','frame','slot','delta'):assert x[f]==y[f]
                for k in s.NAMES[:3]:assert x['scores'][k]==y['scores'][k]
    # Aynı piksel ve pencere denetiminde 'wall' alanı denenen değişikliğin kapısıdır.
    spots={k:dict(v,wall=[x in 'ZP'for x in v['states']])for k,v in row['spots'].items()}
    for v in spots.values():assert len(v['states'])==6 and set(v['states'])<=set(s.STATES)
    check_diffs(dict(row,wall=row['early'],spots=spots),case)
    check_groups(row,previous,case)


def verify(doc):
    check_capture(doc)
    prior=s.read('surface_orchard')
    archive=s.read('wallcontrast')
    assert tuple(doc['records'])==tuple(n+'/'+c for n in s.NETS for c in s.CASES)
    assert tuple(doc['log'])==s.NETS
    for net,lines in doc['log'].items():
        assert len(lines)==48
        rows=s.rowmap(net,lines,prior)
        for case in s.CASES:
            key=net+'/'+case
            check_row(doc['records'][key],prior['records'][key],archive['records'][key],rows,case)
    return True


class TestEarlyContrast(unittest.TestCase):
    def test_columns(self):
        self.assertEqual(s.METHODS,capture.NAMES)
        self.assertEqual(s.wc.METHODS,('plum','plain','full','phase'))
        self.assertEqual(s.COMPARE[:4],tuple(('V3',m)for m in s.METHODS))
        self.assertEqual(len(set(s.COMPARE)),14)
        pixels={m:np.zeros((2,6,2,3),np.uint8)for m in s.METHODS}
        pixels['fresh'][0,1,0,1]=5
        mask=np.zeros((6,2),bool)
        changes=s.changes_for(pixels,mask,mask)
        self.assertEqual(changes['fresh']['outside'],1)
        self.assertEqual(changes['fresh']['scene_total'],5)

    def test_partition(self):
        f=np.zeros((2,6,1,6),bool)
        f[0,:,0,0]=True
        f[0,:,0,2]=[1,1,1,0,0,1]
        f[0,:,0,3]=[0,0,1,0,0,1]
        f[0,:,0,4]=[1,0,0,1,0,0]
        f[0,:,0,5]=np.arange(6)%2
        early,slot,masks=s.groups(f,np.array([[0,0,1,0,0,0]],bool).T)
        self.assertEqual(early[:,0].tolist(),[1,1,0,0,0,0])
        sample=np.zeros((2,6,1,3),np.uint8)
        sample[0,:,0,0]=np.arange(6)
        levels,paths=s.split_groups(masks,slot,{'test':s.sp.fields(sample)})
        self.assertEqual(set(paths),{'ZP','PW','WT','TO','OO'})
        self.assertEqual(paths['ZP']['sums']['movement']['test'][0],[0,1])
        self.assertEqual(levels['P']['sums']['absolute']['test'][1],[0,1])

    def test_record(self):
        doc=s.read('earlycontrast')
        assert verify(doc)
        key='base/flat/walk30'
        row=doc['records'][key]
        row['paths']['ZW']['sums']['movement']['other'][0][1]+=1
        with self.assertRaises(AssertionError):
            check_groups(row,s.read('surface_orchard')['records'][key],'flat/walk30')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
