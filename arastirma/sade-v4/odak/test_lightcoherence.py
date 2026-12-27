"""Giriş değişimi denetiminde değişmeyen yolları, yerel kayıp hesabını ve eski kayıtları doğrula."""
import json,unittest
import numpy as np
import lightcoherence as s
from test_stillpair import compare_rows


def metadata(doc,archive):
    assert doc['frames']==s.FRAMES==768 and doc['strength']==3.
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
    for name in s.SERIES[1:]:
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


def gates(row,old):
    profile=row['profile']
    assert len(profile)==6
    for i,parts in enumerate(profile):
        assert set(parts)=={'active','invalid','phase0','phase1','zero','gap'}
        for key,v in parts.items():
            assert 0<=v['same']<=v['five']<=v['ready']<=v['count']<=row['n']
            assert 0<=v['full']<=v['positive']<=v['ready']
            assert 0<=v['tiny']<=v['coherent']<=v['centre']<=v['positive']
            assert v['coherent']<=v['same']
            for q,tag in (('c','ready'),('h','same')):
                vals=v[q+'_p05_p50_p95']
                assert len(vals)==(3 if v[tag]else 0)
                assert sorted(vals)==vals and all(0.<=u<=255. for u in vals)
                assert 0<=v[q+'sum']<=255*v[tag]
        allrow=parts['active']
        e=old['energy'][i]
        assert allrow['count']==e['on']
        assert parts['zero']['count']==e['positive']
        assert [parts['phase'+str(j)]['count']for j in (0,1)]==e['on_by_slot']
        for name,value in allrow.items():
            if isinstance(value,list):continue
            assert value<=parts['invalid'][name]
            assert value==parts['phase0'][name]+parts['phase1'][name]
            assert value==parts['zero'][name]+parts['gap'][name]
        for name in s.VARS:
            assert allrow[name]==parts['invalid'][name]==row['gate'][name]['count'][i]
    for method in s.VARS:
        info=row['gate'][method]
        assert info['disabled']==info['valid']==0
        assert info['changed']==sum(row['changes'][method]['vs_aspen'])
        assert all(k<=m for k,m in zip(row['changes'][method]['vs_aspen'],info['count'],strict=True))
        tr=info['transitions']
        assert set(tr)==set(s.TAGS)and not any(tr['00']['delta'])
        for i in range(5):
            assert sum(r['count'][i]for r in tr.values())==row['n']
            for j in range(2):
                assert sum(r['count'][i]for k,r in tr.items()if k[j]=='1')==info['count'][i+j]
            score=lambda m:row['scores'][m]['all']['movement'][i]
            assert sum(r['delta'][i]for r in tr.values())==score(method)-score('aspen')
    assert row['gate']['centre']['full_diff']==0
    for w in row['spots'].values():
        for i,(bits,c,h)in enumerate(w['probe']):
            assert 0<=bits<128 and 0<=c<=255 and 0<=h<=255
            if bits&64:assert bits&32 and bits&4
            for j,m in enumerate(s.VARS):
                if not (bits&(32<<j)):assert w['e'][m][i]==w['e']['aspen'][i]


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
            gates(row,before)
            stages(row,before)
            contrast(row,before)
            budget(row)
    return True


class Coherence(unittest.TestCase):
    def test_scope(self):
        src='\n'.join((s.DECL,s.BEFORE,s.INNER,s.AFTER,s.ANCHOR))
        assert s.pins()['plan']==s.PLAN
        for m in s.VARS:
            val=s.variant(src,m)
            assert val.count('addedC*=')==1 and 'if(!usable && slow && speed<.25)'in val
            assert 'smoothstep(.75,2.5,lcC)'in val
            for token in ('was','old_share','own_at','now_at','g_fill','history','imageLoad','texelFetch','g_shown','g_first'):
                for _,code in s.EXTRA[m]:assert token not in code
            with self.assertRaises(AssertionError):s.variant(src+src,m)
        assert 'colour-before[k]'in s.EACH
        assert 'dot(lcMid,lcD)>0.'in s.EACH
        assert 'dot(lcSum,lcSum)-lcEnergy' in s.FINISH

    def test_coherence(self):
        def weights(d):
            x=np.clip((abs(d[0]).max()-.75)/(2.5-.75),0.,1.)
            a=x*x*(3.-2.*x)
            total=d.sum(0)
            energy=(d*d).sum()
            h=np.clip((total@total-energy)/(4.*(energy+15.*.75**2)),0.,1.) if np.all(d[1:]@d[0]>0.) else 0.
            assert 0.<=a*h<=a<=1.
            return a,a*h
        self.assertEqual(weights(np.zeros((5,3))),(0.,0.))
        self.assertEqual(weights(np.full((5,3),.75)),(0.,0.))
        t=np.tile([4.,0.,0.],(5,1))
        self.assertAlmostEqual(weights(t)[1],80./(80.+15.*.75**2))
        for d in ([0.,0.,0.],[-1.,0.,0.],[0.,3.,0.]):
            t[4]=d
            self.assertEqual(weights(t),(1.,0.))
        rng=np.random.default_rng(22061)
        for v in rng.normal(size=(100,5,3))*4.:
            weights(v)

    def test_observed(self):
        p=np.zeros((2,6,2,3),np.uint8)
        flags=np.zeros((2,6,2,6),bool)
        on=np.zeros((6,2),bool)
        p[0,0,0]=[127,4,234]
        on[0,0]=True
        s.observed(p,flags,on)
        flags[0,0,0,3]=True
        with self.assertRaises(AssertionError):s.observed(p,flags,on)
        flags[0,0,0,3]=False
        p[0,0,0,0]&=251
        with self.assertRaises(AssertionError):s.observed(p,flags,on)

    def test_record(self):
        doc=s.read('lightcoherence')
        self.assertTrue(verify(doc))
        key='alt/flat/walk60'
        row=doc['records'][key]
        row['gate']['centre']['count'][0]+=1
        with self.assertRaises(AssertionError):gates(row,s.read('surface_bough')['records'][key])


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
