"""Altı yaşta uzaklaşma, geri dönüş, kare hata ve geçerli geçmiş kesişimleri."""
import unittest
import numpy as np
import stillpair as s
import gladesurface as g


def check_meta(doc,previous):
    meta=doc['capture']
    ref=previous['capture']
    assert doc['frames']==s.FRAMES==576 and doc['strength']==3. and doc['extra']==s.EXTRA
    assert meta['pins']==s.pins() and doc['sources']==s.provenance()
    assert meta['device']==ref['device']==s.DEVICE and meta['compiler']==ref['compiler']
    assert meta['binaries']==ref['binaries'] and set(meta['files'])==set(s.NETS)
    for entry in meta['files'].values():
        assert set(entry)=={'trace','log'}and all(len(v)==64 for v in entry.values())
    kernel=meta['generated']
    for k,v in ref['generated'].items():
        if '/'not in k and k.endswith(('.inc','.spv')):assert kernel[k]==v
    for name in s.VARS:
        for k,v in meta['binaries'].items():
            if k not in ('renodx_il_sade.spv','renodx_il_sade_ga.spv'):assert kernel[name+'/'+k]==v
    old=g.read('energycurve')['costs']['beech']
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


def validate_sums(score):
    f=score['all']
    t=score['transitions']
    assert set(t)==set(s.TAGS)
    step={'movement','common3','cross','toward','away','tv'}
    assert set(f)==step|{'absolute','squared','chroma'}
    for r in [f,*t.values()]:
        for k in r:
            assert len(r[k])==(5 if k in step else 6)and all(type(z)==int and z>=0 for z in r[k])
        for i in range(5):
            assert r['tv'][i]==r['toward'][i]+r['away'][i]
            assert r['cross'][i]<=min(r['away'][i],r['toward'][i])
            assert r['common3'][i]<=3*r['movement'][i]and r['tv'][i]<=r['movement'][i]
    for i in range(5):
        assert f['absolute'][i+1]-f['absolute'][i]==f['away'][i]-f['toward'][i]
        for k in step:assert sum(r[k][i]for r in t.values())==f[k][i]


def compare_rows(case,r,lines):
    n=r['n']
    for name,score in r['scores'].items():
        validate_sums(score)
        f=score['all']
        row=lambda tag:list(map(float,lines[case,name,tag].split()[4:]))
        a,t,ages=row('AROW'),row('RROW'),row('AAGE')
        assert len(a)==len(t)==20 and len(ages)==6
        assert a[2]==n and a[8]==score['peak'] and t[0]==n*3
        v=g.means(f,n)
        labels=('first','first3','mae','last3','rms','temporal','chroma')
        left=[a[i]for i in (3,4,5,6,7,11,15)]+[a[19],*ages,*t[15:]]
        right=[v[label]for label in labels]+[max(ages),*v['ages'],*[x/(3*n)for x in f['away']]]
        left.extend([t[3]+t[5],t[4]+t[5],t[5],t[6],t[7]])
        right.extend(sum(f[k])/(15*n)for k in ('toward','away','cross','away','tv'))
        assert all(abs(x-y)<1.e-10 for x,y in zip(left,right,strict=True))


def check_contrasts(r,old):
    assert set(r['contrasts'])=={a+'/'+b for a,b in s.COMPARE}
    for key,c in r['contrasts'].items():
        a,b=key.split('/')
        if key in old['contrasts']:
            for w in ('worst','worst_step'):assert c[w]==old['contrasts'][key][w]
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
                if a=='beech'and tag in ('00','invalid'):assert not any(row['positive']+row['negative'])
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


def verify(doc):
    previous=g.read('gladesurface')
    check_meta(doc,previous)
    onset=g.read('onsettrace')['records']
    archive=g.read('energycurve')['records']
    assert tuple(doc['records'])==tuple(n+'/'+c for n in s.NETS for c in s.CASES)
    assert set(doc['log'])==set(s.NETS)
    for net,lines in doc['log'].items():
        assert len(lines)==36
        rows=s.rowmap(net,lines,previous)
        for case in s.CASES:
            key=net+'/'+case
            old=previous['records'][key]
            r=doc['records'][key]
            assert r['n']==g.SIZES[case] and r['v3_channels']==36*r['n']
            assert tuple(r['scores'])==tuple(r['sha'])==s.NAMES
            for n in s.NAMES[:3]:
                assert r['sha'][n]==archive[key]['sha'][n]
                assert all(r['scores'][n]['all'][k]==v for k,v in old['scores'][n]['all'].items())
            flags=onset[key]['flags']['scene']
            assert r['valid']==[z['b0_n0'][1]+z['b0_nplus'][1]for z in flags]
            assert r['possible']==[z['b0_nplus'][1]for z in flags]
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


class Pair(unittest.TestCase):
    def test_scope(self):
        stub='barrier();\n'+s.ANCHOR+'\no=v4_picture(x,p,q);'
        for name in s.VARS:
            out=s.variant(stub,name)
            self.assertEqual(out.replace(s.EXTRA[name],''),stub)
            self.assertIn('v4_gap==0.',out)
            self.assertIn('v4_change==0.',out)
            self.assertIn('v4_valid',out)
            with self.assertRaises(AssertionError):s.variant(stub+stub,name)

    def test_reversals(self):
        y=np.zeros((2,6,1,3),np.uint8)
        y[0,:,0,0]=[4,1,0,0,2,1]
        y[1,:,0,0]=[0,0,3,0,0,0]
        f=s.fields(y)
        self.assertEqual(f['toward'].ravel().tolist(),[3,1,3,0,1])
        self.assertEqual(f['away'].ravel().tolist(),[0,3,0,2,0])
        self.assertEqual(f['tv'].ravel().tolist(),[3,4,3,2,1])

    def test_stored(self):
        doc=g.read('stillpair')
        self.assertTrue(verify(doc))
        r=doc['records']['base/flat/walk30']
        r['scores']['origin']['transitions']['11']['toward'][3]+=1
        with self.assertRaises(AssertionError):validate_sums(r['scores']['origin'])
        lines=doc['log']['alt']
        lines[0]+='0'
        with self.assertRaises(AssertionError):s.rowmap('alt',lines,g.read('gladesurface'))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
