"""İki katsayı tanısının kontrollerini ve altı yaşlık hata ayrımlarını denetle."""
import unittest
import numpy as np
import energycurve as e
import gladesurface as g


def check_build(doc,old):
    meta=doc['capture']
    ref=old['capture']
    assert meta['device']==ref['device']==g.DEVICE
    assert meta['pins']==e.pins() and doc['sources']==e.provenance()
    assert meta['compiler']==ref['compiler'] and meta['binaries']==ref['binaries']
    assert doc['extra']==e.EXTRA and set(meta['files'])==set(e.NETS)
    for entry in meta['files'].values():
        assert set(entry)=={'trace','log'} and all(len(v)==64 for v in entry.values())
    m=meta['generated']
    for key,value in ref['generated'].items():
        if '/'not in key and key.endswith(('.inc','.spv')):assert m[key]==value
    cost=doc['costs']
    assert set(cost)==set(e.NAMES[1:])
    for n,c in cost.items():
        hashes=m if n in e.VARS else ref['generated']
        assert c['source']==hashes[n+'/v.comp'] and c['includes']==cost['maple']['includes']
        if n not in e.VARS:assert c['perf']==g.read('cost-glade')[n]['perf']
        for k in ('perf','vulkan','vulkan_ga'):
            if k!='perf':
                suffix='_ga'if k=='vulkan_ga'else''
                assert c[k]['sha256']==hashes[n+'/renodx_il_sade'+suffix+'.spv']
            if n in e.VARS:
                for term in ('image_reads','image_writes','barriers'):
                    assert c[k][term]==cost['maple'][k][term]
    for n in e.VARS:
        for b,v in meta['binaries'].items():
            if b not in ('renodx_il_sade.spv','renodx_il_sade_ga.spv'):assert m[n+'/'+b]==v
    for k in ('source','vulkan','perf','vulkan_ga'):
        assert len({v[k]if k=='source'else v[k]['sha256'] for v in cost.values()})==4


def check_case(c,r,old,lines):
    n=g.SIZES[c]
    assert r['counts']==old['counts'] and r['on']==[z['on'] for z in old['energy']]
    assert r['v3_channels']==n*36
    assert tuple(r['scores'])==tuple(r['sha'])==tuple(r['peak'])==e.NAMES
    for name,scores in r['scores'].items():
        assert len(r['sha'][name])==64 and tuple(scores)==g.GROUPS
        if name not in e.VARS:assert scores==old['scores'][name]
        for group,fields in scores.items():
            assert set(fields)=={'absolute','squared','chroma','movement','common3','away'}
            assert all(c<=3*d for c,d in zip(fields['common3'],fields['movement'],strict=True))
            for k,a in fields.items():
                assert len(a)==(5 if k in ('movement','common3','away')else 6)
                assert all(type(v)==int and v>=0 for v in a)
                if not r['counts'][group]:assert not any(a)
        for total,x,y in [('all','on','off'),('on','open_on','gap_on'),('off','open_off','gap_off'),('off','later','never')]:
            for key in scores[total]:
                assert [a+b for a,b in zip(scores[x][key],scores[y][key],strict=True)]==scores[total][key]
        row=lambda tag:list(map(float,lines[c,name,tag].split()[4:]))
        a,t,ages=row('AROW'),row('RROW'),row('AAGE')
        assert len(a)==len(t)==20 and len(ages)==6
        assert a[2]==n and a[8]==r['peak'][name] and t[0]==n*3
        full=scores['all']
        v=g.means(full,n)
        labels=('first','first3','mae','last3','rms','temporal','chroma')
        ls=[a[i] for i in [3,4,5,6,7,11,15]]+[a[19],t[6],*ages,*t[15:]]
        rs=[v[label]for label in labels]+[max(ages),v['away'],*v['ages'],*[x/(3*n)for x in full['away']]]
        assert all(abs(x-y)<1.e-10 for x,y in zip(ls,rs,strict=True))
    keys={x+'/'+y for x in e.NAMES[:3]for y in e.VARS}
    assert set(r['contrasts'])==keys==set(r['changes'])
    for names,d in r['contrasts'].items():
        a,b=names.split('/')
        changes=r['changes'][names]
        if a!='V3':
            assert changes['off']==changes['control']==0
            assert all(0<=x<=y for x,y in zip(changes['changed'],r['on'],strict=True))
            assert (r['sha'][a]==r['sha'][b])==(not any(changes['changed']))
        for event in ('worst','worst_step'):
            w=d[event]
            assert w['patch']['delta']<=25*w['pixel']['delta']
            for item in w.values():
                assert 0<=item['frame']<12 and (1 if event=='worst'else 2)<=item['age']<=6
                assert 5<=item['x']<379 and 5<=item['y']<211
        assert set(d['split'])=={'absolute','movement','common3','chroma','away'}
        for k,stats in d['split'].items():
            step=k in ('movement','common3','away')
            tags=['00','01','10','11']if step else ['current_on','current_off']
            first=['first_on','first_off']
            assert set(stats)==set(tags+first)
            length=5 if step else 6
            for group,f in stats.items():
                assert set(f)=={'n','positive','negative','worse','better'}
                assert all(len(z)==length and all(type(w)==int and w>=0 for w in z)for z in f.values())
                for i in range(length):
                    assert f['worse'][i]+f['better'][i]<=f['n'][i]
                    for v,w in [('positive','worse'),('negative','better')]:
                        assert f[v][i]>=f[w][i] and bool(f[v][i])==bool(f[w][i])
                if a!='V3' and group in ('00','current_off'):assert not any(f['positive']+f['negative'])
            for i in range(length):
                sel=lambda field,names:sum(stats[group][field][i]for group in names)
                for field in stats[first[0]]:assert sel(field,tags)==sel(field,first)
                if step:
                    assert sel('n',('10','11'))==r['on'][i]
                    assert sel('n',('01','11'))==r['on'][i+1]
                else:assert stats['current_on']['n'][i]==r['on'][i]
                for label,names in [('all',tags),('on',first[:1]),('off',first[1:])]:
                    assert sel('n',names)==r['counts'][label]
                    amount=lambda name:r['scores'][name][label][k][i]
                    assert sel('positive',names)-sel('negative',names)==amount(b)-amount(a)


def verify(doc):
    assert doc['strength']==3. and doc['frames']==e.FRAMES==576
    old=g.read('gladesurface')
    check_build(doc,old)
    assert set(doc['log'])==set(e.NETS)
    assert tuple(doc['records'])==tuple(n+'/'+c for n in e.NETS for c in e.CASES)
    for net,logs in doc['log'].items():
        assert len(logs)==36
        lines=e.rows(net,logs,old)
        for c in e.CASES:
            key=net+'/'+c
            check_case(c,doc['records'][key],old['records'][key],lines)
    return True


class EnergyCurve(unittest.TestCase):
    def test_variants(self):
        text='barrier();\n'+e.ANCHOR+'\nfloat amountC=gap+addedC;'
        for key in e.VARS:
            modified=e.variant(text,key)
            self.assertEqual(modified.replace(e.EXTRA[key],''),text)
            with self.assertRaises(AssertionError):e.variant(text+text,key)
        self.assertEqual(e.EXTRA['square'].strip(),'addedC*=addedC;')
        self.assertIn('sqrt(energyR/max(energyF,1.e-12))',e.EXTRA['rho2'])

    def test_limits(self):
        f,r,b,n=np.meshgrid([0.,1.e-15,.001,1.,3.],[0.,.0001,.25,3.],[0.,.5,1.],[0.,.5,1.])
        k=n*(1.-b)*np.maximum(f-2*r-.000328,0.)/(f+r+.000328+.218*f)
        rho=np.maximum(0.,1.-np.sqrt(r/np.maximum(f,1.e-12)))
        for y in (k*k,k*rho*rho):
            self.assertTrue(np.all((y>=0)&(y<=k)&(k<=1.-b)))
            self.assertTrue(np.array_equal(y>0,k>0))

    def test_stored(self):
        doc=g.read('energycurve')
        self.assertTrue(verify(doc))
        old=g.read('gladesurface')
        doc['log']['base'][0]+='0'
        with self.assertRaises(AssertionError):e.rows('base',doc['log']['base'],old)
        doc['costs']['square']['perf']['image_reads']+=1
        with self.assertRaises(AssertionError):check_build(doc,old)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
