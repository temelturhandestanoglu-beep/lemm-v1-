"""İki katkı denetiminde değişmeyen yolları, yerel kayıp hesabını ve eski kayıtları doğrula."""
import json,unittest
import numpy as np
import pairsupport as s
from test_stillpair import compare_rows


def metadata(doc,archive):
    assert doc['frames']==s.FRAMES==576 and doc['strength']==3.
    assert doc['sources']==s.provenance() and doc['extra']==json.loads(json.dumps(s.EXTRA))
    m=doc['capture']
    old=archive['capture']
    assert m['pins']==s.pins() and m['binaries']==old['binaries']
    assert m['device']==old['device']==s.DEVICE and m['compiler']==old['compiler']
    assert set(m['files'])==set(s.NETS) and all(len(h)==64 for r in m['files'].values()for h in r.values())
    for k,v in old['generated'].items():
        if '/'not in k and k.endswith(('.inc','.spv')):assert m['generated'][k]==v
    costs=doc['costs']
    assert tuple(costs)==('rowan',*s.VARS)
    for suffix in ('','_ga'):
        tag='vulkan'+suffix
        assert len({v[tag]['sha256']for v in costs.values()})==3
        for name,row in costs.items():
            source=old if name=='rowan'else m
            assert source['generated'][name+'/renodx_il_sade'+suffix+'.spv']==row[tag]['sha256']
            for k in ('image_reads','image_writes','barriers'):
                assert row[tag][k]==costs['rowan'][tag][k]
    for name in s.VARS:
        for k,v in m['binaries'].items():
            if k not in ('renodx_il_sade.spv','renodx_il_sade_ga.spv'):
                assert m['generated'][name+'/'+k]==v


def stages(row,old):
    assert row['active']==[z['on']for z in old['energy']] and row['wall']==old['wall']
    stages=row['stages']
    assert tuple(stages)==s.STATES
    for key,part in stages.items():
        prior=old['transitions'][key]
        assert part['count']==prior['count']
        assert tuple(part['sse'])==s.NAMES
        for k,values in part['sse'].items():
            assert len(values)==5 and all(type(x)is int and x>=0 for x in values)
            if k in s.NAMES[:4]:assert values==prior['sse'][k]
            if '1'not in key and k in s.NAMES[2:]:assert values==part['sse']['aspen']
    for i in range(5):
        assert sum(t['count'][i]for t in stages.values())==row['n']
        for k in s.NAMES:
            for tag in s.TAGS:
                n=sum(t['sse'][k][i]for name,t in stages.items()if name.replace('2','0')==tag)
                assert n==row['scores'][k]['transitions'][tag]['movement'][i]
    assert tuple(row['changes'])==s.VARS
    for name,change in row['changes'].items():
        assert change['off']==change['control']==0
        for tag,ref in (('changed','rowan'),('vs_aspen','aspen')):
            assert all(0<=x<=y for x,y in zip(change[tag],row['active'],strict=True))
            assert bool(any(change[tag]))==(row['sha'][name]!=row['sha'][ref])


def budget(row):
    assert tuple(row['budget'])==s.VARS
    for m,fields in row['budget'].items():
        assert tuple(fields)==('movement','absolute','away')
        for k,values in fields.items():
            assert set(values)=={'gain','loss','kept','lost','recovered','remaining','extra_gain','extra_loss'}
            steps=5 if k!='absolute'else 6
            assert all(len(y)==steps for y in values.values())
            for i in range(steps):
                v={k:z[i]for k,z in values.items()}
                assert all(type(z)is int and z>=0 for z in v.values())
                assert v['loss']==v['recovered']+v['remaining']
                assert v['gain']==v['lost']+v['kept']
                metric=lambda n:row['scores'][n]['all'][k][i]
                assert metric('rowan')-metric('aspen')==v['loss']-v['gain']
                for name,label in [('rowan','loss'),(m,'remaining')]:
                    parts=row['contrasts']['aspen/'+name]['split'][k]
                    added=v['extra_loss']if name==m else 0
                    saved=v['kept']+v['extra_gain']if name==m else v['gain']
                    assert sum(parts[a]['positive'][i]for a in ('first_on','first_off'))==v[label]+added
                    assert sum(parts[a]['negative'][i]for a in ('first_on','first_off'))==saved
                assert metric(m)-metric('aspen')==v['remaining']+v['extra_loss']-v['kept']-v['extra_gain']


def contrast(row,old):
    assert set(row['contrasts'])==set(row['windows'])=={a+'/'+b for a,b in s.COMPARE}
    for name,rec in row['contrasts'].items():
        a,b=name.split('/')
        if name in old['contrasts']:assert rec==old['contrasts'][name]
        vals=row['windows'][name]
        assert vals['sse'][b]-vals['sse'][a]==rec['worst_step']['patch']['delta']
        for key,d in row['contrasts'].items():
            p,q=key.split('/')
            assert vals['sse'][q]-vals['sse'][p]<=d['worst_step']['patch']['delta']
        assert all(0<=x and 0<=y and x+y<=25 for x,y in zip(vals['active'],vals['wall'],strict=True))
        for tag in ('worst','worst_step'):
            for shape,p in rec[tag].items():
                spot=row['spots'][str(p['x'])+'/'+str(p['y'])]
                i=p['age']-1
                assert p['frame']==spot['start']+i
                for j,state in enumerate(spot['state']):
                    assert state in (0,1,2)and spot['slot'][j]==(spot['start']+j)%2
                    if state!=1:
                        assert spot['k'][j]==0
                        assert all(spot['e'][m][j]==spot['e']['aspen'][j]for m in s.NAMES[3:])
                if shape=='pixel':
                    def loss(m):
                        e=np.array(spot['e'][m])
                        if tag=='worst':return int(abs(e[i]).sum())
                        assert i>=1
                        return int(((e[i]-e[i-1])**2).sum())
                    assert loss(b)-loss(a)==p['delta']
        assert set(rec['split'])=={'absolute','movement','away','common3','chroma'}
        for k,parts in rec['split'].items():
            step=k in ('movement','away','common3')
            tags=s.TAGS if step else ('current_off','current_on')
            assert set(parts)=={*tags,'first_off','first_on'}
            for i in range(5 if step else 6):
                for section in (tags,('first_off','first_on')):
                    total=lambda v:sum(parts[m][v][i]for m in section)
                    assert total('n')==row['n']
                    for key in section:
                        z=parts[key]
                        assert z['worse'][i]+z['better'][i]<=z['n'][i]
                        assert 0<=z['worse'][i]<=z['positive'][i]and 0<=z['better'][i]<=z['negative'][i]
                    metric=lambda n:row['scores'][n]['all'][k][i]
                    assert total('positive')-total('negative')==metric(b)-metric(a)
                if a in s.NAMES[2:]:
                    off=parts['00'if step else'current_off']
                    assert not off['positive'][i]and not off['negative'][i]


def verify(doc):
    archive=s.read('surface_bough')
    metadata(doc,archive)
    assert tuple(doc['records'])==tuple(n+'/'+c for n in s.NETS for c in s.CASES)
    assert tuple(doc['log'])==s.NETS
    for net,lines in doc['log'].items():
        assert len(lines)==36
        rows=s.rowmap(net,lines,archive)
        for case in s.CASES:
            key=net+'/'+case
            row=doc['records'][key]
            before=archive['records'][key]
            assert row['n']==s.g.SIZES[case]
            assert tuple(row['scores'])==tuple(row['sha'])==s.NAMES
            for n in s.NAMES[:4]:
                assert row['sha'][n]==before['sha'][n]
                assert all(row['scores'][n]['all'][k]==v for k,v in before['scores'][n]['all'].items())
            compare_rows(case,row,rows)
            stages(row,before)
            contrast(row,before)
            budget(row)
    return True


class Support(unittest.TestCase):
    def test_scope(self):
        src='\n'.join((s.DECL,s.ANCHOR,s.AFTER))
        assert s.pins()['plan']==s.PLAN
        for m in s.VARS:
            value=s.variant(src,m)
            assert value.count('addedC*=')==1
            assert '1.-dot(psE,psE)/max(dot(psD,psD),1.e-12)'in value
            with self.assertRaises(AssertionError):s.variant(src+src,m)

    def test_bounds(self):
        d=np.array([[0.,0.,0.],[1.,2.,3.],[-.1,0.,.1]])
        for factor,h in ((1.,1.),(0.,0.),(-1.,0.),(.5,.75),(2.,0.)):
            v=d*factor
            a=np.clip(1.-np.sum((d-v)**2,1)/np.maximum(1.e-12,np.sum(d*d,1)),0.,1.)
            np.testing.assert_allclose(a,[1.,h,h],atol=1.e-15)
            for known in (0.,.5,1.):
                w=.37*(1.-known*a)
                assert (w>=0.).all()and(w<=.37).all()

    def test_accounts(self):
        x,y,z=np.indices((5,5,5)).reshape(3,-1)
        t=s.account(x,y,z)
        np.testing.assert_array_equal(t['remaining']+t['extra_loss'],np.maximum(z-x,0))
        np.testing.assert_array_equal(t['kept']+t['extra_gain'],np.maximum(x-z,0))
        np.testing.assert_array_equal(t['lost']+t['extra_loss'],np.maximum(z-y,0))
        np.testing.assert_array_equal(t['recovered']+t['extra_gain'],np.maximum(y-z,0))

    def test_record(self):
        doc=s.read('pairsupport')
        self.assertTrue(verify(doc))
        row=doc['records']['alt/flat/walk60']
        row['budget']['settled']['movement']['recovered'][0]+=1
        with self.assertRaises(AssertionError):budget(row)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
