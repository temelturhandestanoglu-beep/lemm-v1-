"""Kısmi destek ve yaş sınırının yön, adım, geçiş ve başvuru denetimi."""
import unittest
import numpy as np
import pairage as s
from test_stillpair import compare_rows,validate_sums
import gladesurface as g


def check_meta(doc,previous):
    meta=doc['capture']
    ref=previous['capture']
    assert doc['frames']==s.FRAMES==768 and doc['strength']==3. and doc['extra']==s.EXTRA
    assert meta['pins']==s.pins() and doc['sources']==s.provenance()
    assert meta['device']==ref['device']==s.DEVICE and meta['compiler']==ref['compiler']
    assert meta['binaries']==ref['binaries'] and set(meta['files'])==set(s.NETS)
    for entry in meta['files'].values():
        assert set(entry)=={'trace','log'}and all(len(v)==64 for v in entry.values())
    kernel=meta['generated']
    for k,v in ref['generated'].items():
        if '/'not in k and k.endswith(('.inc','.spv')):assert kernel[k]==v
    for name in s.SERIES[1:]:
        for k,v in meta['binaries'].items():
            if k not in ('renodx_il_sade.spv','renodx_il_sade_ga.spv'):assert kernel[name+'/'+k]==v
    old=g.read('stillpair')['costs']['beech']
    costs=doc['costs']
    assert set(costs)=={'beech',*s.VARS}
    for suffix in ('','_ga'):
        tag='vulkan'+suffix
        assert old[tag]==costs['beech'][tag]
        assert len({row[tag]['sha256']for row in costs.values()})==3
        for name in s.VARS:
            actual=costs[name][tag]
            assert kernel[name+'/renodx_il_sade'+suffix+'.spv']==actual['sha256']
            assert all(actual[t]==old[tag][t] for t in ('image_reads','image_writes','barriers'))


def check_contrasts(r,old):
    assert set(r['contrasts'])=={a+'/'+b for a,b in s.COMPARE}
    for key,c in r['contrasts'].items():
        a,b=key.split('/')
        if key in old['contrasts']:
            assert c==old['contrasts'][key]
        for name,k in [('worst','absolute'),('worst_step','movement')]:
            assert c[name]['patch']['delta']<=25*c[name]['pixel']['delta']
            for label,p in c[name].items():
                spot=r['spots'][str(p['x'])+'/'+str(p['y'])]
                j=p['age']-1
                assert spot['start']+j==p['frame'] and 0<=p['frame']<12
                if label=='pixel':
                    def val(method):
                        d=np.array(spot['e'][method])
                        assert d.shape==(6,3)
                        if k=='absolute':return abs(d[j]).sum()
                        assert j>=1
                        return ((d[j]-d[j-1])**2).sum()
                    assert int(val(b)-val(a))==p['delta']
        assert set(c['split'])=={'absolute','chroma','movement','toward','away'}
        for k,parts in c['split'].items():
            step=k in ('movement','toward','away')
            assert set(parts)==(set(s.TAGS)if step else {'valid','invalid'})
            for tag,row in parts.items():
                assert set(row)=={'positive','negative','n','worse','better'}
                count=r['transitions'][tag] if step else (r['valid']if tag=='valid'else[r['n']-u for u in r['valid']])
                assert row['n']==count
                if a=='halfway' and b=='partial' and tag in ('11','valid'):assert not any(row['positive']+row['negative'])
                for i in range(len(count)):
                    assert 0<=row['worse'][i]+row['better'][i]<=count[i]
                    for sign,direction in [('positive','worse'),('negative','better')]:
                        assert 0<=row[direction][i]<=row[sign][i]and bool(row[sign][i])==bool(row[direction][i])
                    if step:
                        value=lambda method:r['scores'][method]['transitions'][tag][k][i]
                        assert row['positive'][i]-row['negative'][i]==value(b)-value(a)
            for i in range(5 if step else 6):
                value=lambda method:r['scores'][method]['all'][k][i]
                assert sum(row['positive'][i]-row['negative'][i]for row in parts.values())==value(b)-value(a)


def check_strata(r,flags):
    for label,record in r['at_old'].items():
        assert label in ('beech','halfway')
        p=record['patch']
        values=record['sse']
        assert p==r['contrasts']['V3/'+label]['worst_step']['patch']
        assert values[label]-values['V3']==p['delta']
        for name in s.NAMES[1:]:
            assert values[name]-values['V3']<=r['contrasts']['V3/'+name]['worst_step']['patch']['delta']
    assert set(r['at_old'])=={'beech','halfway'}
    for z in r['strata']:
        assert 1<=z['age']<=6
        assert z['prev'] in ((-1,)if z['age']==1 else (0,1))
        assert all(z[k]in (0,1)for k in ('valid','gate','slot','b0'))
        if z['valid']:assert z['b0'] and z['uclass']==2 and not z['vs_half'][0]
        if z['gate']:assert z['b0'] and z['nclass']>0
        if not (z['gate']and z['uclass']):assert not any(z['changed'])
        m=z['count']
        assert m>0 and all(0<=k<=m for k in z['changed']+z['vs_half'])
        for a in ('u','n'):
            t=z[a+'class']
            total=z[a+'sum']
            assert t in (0,1,2)and 0<=total<=255*m
            if t!=1:assert total==255*m*(t//2)
        for f in z['scores'].values():
            assert len(f)==4 and all(type(k)is int and k>=0 for k in f)
            if z['age']==1:assert f[1:]==[0,0,0]
    for i,h in enumerate(flags):
        rows=[z for z in r['strata']if z['age']==i+1]
        count=lambda cond:sum(z['count']for z in rows if cond(z))
        assert count(lambda z:True)==r['n']
        assert count(lambda z:z['valid'])==r['valid'][i]
        assert count(lambda z:z['gate']and z['uclass'])==r['possible'][i]
        for j,method in enumerate(s.VARS):
            for k in ('changed','vs_half'):
                assert sum(z[k][j]for z in rows)==r['changes'][method][k][i]
        for b in (0,1):
            group=lambda z:z['b0']and z['valid']==b
            assert count(lambda z:group(z)and not z['nclass'])==h['b0_n0'][b]
            assert count(lambda z:group(z)and z['nclass']>0)==h['b0_nplus'][b]
            assert count(lambda z:group(z)and z['nclass']==2)==h['b0_n1'][b]
        assert count(lambda z:z['b0']and z['nclass']and not z['slot'])==h['active_slot0']
        for method in s.NAMES:
            ref=r['scores'][method]
            assert sum(z['scores'][method][0]for z in rows)==ref['all']['absolute'][i]
            if not i:continue
            for tag in s.TAGS:
                part=[z for z in rows if str(z['prev'])+str(z['valid'])==tag]
                assert sum(z['count']for z in part)==r['transitions'][tag][i-1]
                for col,k in enumerate(('movement','away','toward'),1):
                    assert sum(z['scores'][method][col]for z in part)==ref['transitions'][tag][k][i-1]


def verify(doc):
    previous=g.read('gladesurface')
    check_meta(doc,previous)
    onset=g.read('onsettrace')['records']
    archive=g.read('stillpair')['records']
    assert tuple(doc['records'])==tuple(n+'/'+c for n in s.NETS for c in s.CASES)
    assert set(doc['log'])==set(s.NETS)
    for net,lines in doc['log'].items():
        assert len(lines)==36
        rows=s.rowmap(net,lines,previous)
        for case in s.CASES:
            key=net+'/'+case
            old=archive[key]
            r=doc['records'][key]
            assert r['n']==g.SIZES[case] and r['v3_channels']==36*r['n']
            assert tuple(r['scores'])==tuple(r['sha'])==s.NAMES
            for n in s.NAMES[:3]:
                assert r['sha'][n]==archive[key]['sha'][n]
                assert r['scores'][n]==old['scores'][n]
            flags=onset[key]['flags']['scene']
            assert r['valid']==[z['b0_n0'][1]+z['b0_nplus'][1]for z in flags]
            check_strata(r,flags)
            tr=r['transitions']
            for i in range(5):
                assert sum(tr[t][i]for t in s.TAGS)==r['n']
                assert tr['10'][i]+tr['11'][i]==r['valid'][i]
                assert tr['01'][i]+tr['11'][i]==r['valid'][i+1]
            assert set(r['changes'])==set(s.VARS)
            for name,d in r['changes'].items():
                assert d['control']==d['outside']==0
                assert all(0<=x<=y for x,y in zip(d['changed'],r['possible'],strict=True))
                assert (r['sha'][name]==r['sha']['beech'])==(not any(d['changed']))
            compare_rows(case,r,rows)
            check_contrasts(r,old)
    return True


class PairAge(unittest.TestCase):
    def test_scope(self):
        stub='barrier();\n'+s.ANCHOR+'\no=v4_picture(x,p,q);'
        self.assertEqual(s.pins()['plan'],s.PLAN)
        self.assertNotIn('v4_valid',s.GATE)
        for name in s.VARS:
            out=s.variant(stub,name)
            self.assertEqual(out.replace(s.EXTRA[name],''),stub)
            self.assertIn('v4_gap==0.',out)
            self.assertIn('v4_change==0.',out)
            self.assertIn('length(g_moves*pc.mscale)<.25',out)
            self.assertIn('g_new>0.',out)
            self.assertIn('wPA=.5*clamp(g_used,0.,1.);',out)
            self.assertEqual(out.count(',wPA);'),2)
            with self.assertRaises(AssertionError):s.variant(stub+stub,name)

    def test_limit(self):
        rng=np.random.default_rng(22004)
        d=np.r_[0.,1.,2.,255.,rng.uniform(0,255,1024)]
        for u in (0.,.5,1.):
            for n in (1.e-6,.25,.75,1.):
                w=.5*u*n/np.sqrt(n*n+(.5*d)**2)
                self.assertTrue((w>=0.).all()and(w<=.5*u).all())
                self.assertTrue((w*d<=u*n+1.e-14).all())
                self.assertAlmostEqual(w[0],.5*u)
                # D etki ile orantılı azalırsa sınırın katsayısı sabit.
                np.testing.assert_allclose(.5*u*n/np.hypot(n,.5*d*n),.5*u/np.hypot(1.,.5*d))
        self.assertIn('g_new*inversesqrt(g_new*g_new+dPA*dPA)',s.EXTRA['aged'])

    def test_observer(self):
        flags=np.zeros((2,6,3,6),bool)
        probe=np.zeros((2,6,3,3),np.uint8)
        flags[0,1,1,[0,2]]=True
        probe[0,1,1]=[21,164,255]
        self.assertEqual(int(s.observe(probe,flags).sum()),1)
        probe[0,1,1,0]|=2
        with self.assertRaises(AssertionError):s.observe(probe,flags)
        probe[0,1,1,0]=21
        flags[0,1,1,2]=False
        with self.assertRaises(AssertionError):s.observe(probe,flags)

    def test_reversals(self):
        y=np.zeros((2,6,1,3),np.uint8)
        y[0,:,0,0]=[4,1,0,0,2,1]
        y[1,:,0,0]=[0,0,3,0,0,0]
        f=s.sp.fields(y)
        self.assertEqual(f['toward'].ravel().tolist(),[3,1,3,0,1])
        self.assertEqual(f['away'].ravel().tolist(),[0,3,0,2,0])
        self.assertEqual(f['tv'].ravel().tolist(),[3,4,3,2,1])

    def test_stored(self):
        doc=g.read('pairage')
        self.assertTrue(verify(doc))
        r=doc['records']['base/flat/walk30']
        r['scores']['aged']['transitions']['11']['toward'][3]+=1
        with self.assertRaises(AssertionError):validate_sums(r['scores']['aged'])
        lines=doc['log']['alt']
        lines[0]+='0'
        with self.assertRaises(AssertionError):s.rowmap('alt',lines,g.read('gladesurface'))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
