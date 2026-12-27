"""Giriş değişimi denetiminde değişmeyen yolları, yerel kayıp hesabını ve eski kayıtları doğrula."""
import json,unittest
import numpy as np
import exposurepair as s
from test_stillpair import compare_rows


def metadata(doc,archive,light):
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
    assert tuple(costs)==('rowan','coherent',*s.VARS)
    for suffix in ('','_ga'):
        tag='vulkan'+suffix
        assert len({v[tag]['sha256']for v in costs.values()})==4
        for name,row in costs.items():
            source=dict(rowan=old,coherent=light['capture']).get(name,m)
            if name in ('rowan','coherent'):assert row==light['costs'][name]
            assert source['generated'][name+'/renodx_il_sade'+suffix+'.spv']==row[tag]['sha256']
            for k in ('image_reads','image_writes','barriers'):
                assert row[tag][k]==costs['rowan'][tag][k]
    for name in s.SERIES[1:]:
        for k,v in m['binaries'].items():
            if k not in ('renodx_il_sade.spv','renodx_il_sade_ga.spv'):
                assert m['generated'][name+'/'+k]==v


def stages(row,old):
    assert row['active']==old['active'] and row['wall']==old['wall']
    stages=row['stages']
    assert tuple(stages)==s.STATES
    for key,part in stages.items():
        prior=old['stages'][key]
        assert part['count']==prior['count']
        assert tuple(part['sse'])==s.NAMES
        for k,values in part['sse'].items():
            assert len(values)==5 and all(type(x)is int and x>=0 for x in values)
            if k in s.NAMES[:5]:assert values==prior['sse'][k]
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
        for tag,ref in (('changed','coherent'),('vs_aspen','aspen')):
            assert all(0<=x<=y for x,y in zip(change[tag],row['gate']['coherent']['count'],strict=True))
            assert bool(any(change[tag]))==(row['sha'][name]!=row['sha'][ref])


def budget(row,base):
    assert tuple(row['budget'][base])==s.VARS
    for m,fields in row['budget'][base].items():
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
                assert metric(base)-metric('aspen')==v['loss']-v['gain']
                for name,label in [(base,'loss'),(m,'remaining')]:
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
    p=row['profile']
    assert tuple(p)==('all',*s.BUCKETS,'zero','gap','phase0','phase1')
    for key,t in p.items():
        for i,n in enumerate(t['count']):
            assert 0<=n<=p['all']['count'][i]<=row['active'][i]
            assert 0<=t['tinyD'][i]<=t['corr'][i]<=n
            assert 0<=t['tinyE'][i]<=t['residual'][i]<=n
            assert 0<=t['full'][i]<=t['residual'][i]
        for k in 'de':
            q=t[k+'_p05_p50_p95']
            assert len(q)==(3 if sum(t['count'])else 0) and sorted(q)==q
            assert all(0<=v<=255 for v in q) and 0<=t[k+'_sum']<=sum(t['count'])*255
    assert not any(p['both_flat']['corr']) and p['both_flat']['count']==p['both_flat']['full']
    assert not any(p['opposed']['corr'])
    for k,value in p['all'].items():
        if '_p05'in k:continue
        for parts in (s.BUCKETS,('zero','gap'),('phase0','phase1')):
            np.testing.assert_array_equal(value,np.sum([p[h][k]for h in parts],axis=0))
    for key in ('zero','gap','phase0','phase1'):
        assert p[key]['count']==[v[key]['coherent']for v in old['profile']]
    for method in ('coherent',*s.VARS):
        info=row['gate'][method]
        if method=='coherent':assert info==old['gate']['coherent']
        else:
            assert info['changed']==sum(row['changes'][method]['vs_aspen'])
            assert all(k<=m for k,m in zip(row['changes'][method]['vs_aspen'],info['count'],strict=True))
        assert info['count']==p['all']['count'if method=='coherent'else method]
        assert info['disabled']==info['valid']==0 and len(info['count'])==6
        tr=info['transitions']
        assert set(tr)==set(s.TAGS)and not any(tr['00']['delta'])
        for i in range(5):
            assert sum(r['count'][i]for r in tr.values())==row['n']
            for j in range(2):
                assert sum(r['count'][i]for k,r in tr.items()if k[j]=='1')==info['count'][i+j]
            score=lambda m:row['scores'][m]['all']['movement'][i]
            assert sum(r['delta'][i]for r in tr.values())==score(method)-score('aspen')
    assert row['gate']['residual']['full_diff']==0
    for w in row['spots'].values():
        for i,(bits,d,e)in enumerate(w['probe']):
            assert 0<=bits<128 and 0<=d<=255 and 0<=e<=255
            assert bool(bits&1)==bool(w['light'][i][0]&64)
            if bits&64:assert e==255 and w['e']['residual'][i]==w['e']['coherent'][i]
            for j,m in enumerate(s.VARS):
                if not (bits&(2<<j)):assert w['e'][m][i]==w['e']['aspen'][i]


def verify(doc):
    from test_lightcoherence import verify as controls
    archive=s.read('surface_bough')
    light=s.read('lightcoherence')
    assert controls(light)
    metadata(doc,archive,light)
    assert tuple(doc['records'])==tuple(n+'/'+c for n in s.NETS for c in s.CASES)
    assert tuple(doc['log'])==s.NETS
    for net,lines in doc['log'].items():
        assert len(lines)==36
        rows=s.rowmap(net,lines,archive,light)
        for case in s.CASES:
            key=net+'/'+case
            row=doc['records'][key]
            before=light['records'][key]
            assert row['n']==s.g.SIZES[case]
            assert tuple(row['scores'])==tuple(row['sha'])==s.NAMES
            for n in s.NAMES[:5]:
                assert row['sha'][n]==before['sha'][n] and row['scores'][n]==before['scores'][n]
            compare_rows(case,row,rows)
            gates(row,before)
            stages(row,before)
            contrast(row,before)
            assert tuple(row['budget'])==('rowan','coherent')
            for base in row['budget']:budget(row,base)
    return True


class Exposure(unittest.TestCase):
    def test_scope(self):
        src='\n'.join((s.lc.DECL,s.lc.BEFORE,s.lc.INNER,s.lc.AFTER,s.lc.ANCHOR))
        b=s.lc.variant(src,'coherent')
        assert s.pins()['plan']==s.PLAN
        for m in s.VARS:
            val=s.variant(b,m)
            assert val.count('addedC*=')==2 and 'if(!usable && slow && speed<.25)'in val
            assert 'addedC*=lcA*lcH;\n        addedC*=ep' in val
            assert ('epRatio'in val)==(m=='corr') and ('epResid'in val)==(m=='residual')
            for token in ('was','old_share','own_at','now_at','g_fill','history','imageLoad','texelFetch','g_shown','g_first'):
                for _,code in s.EXTRA[m]:assert token not in code
            with self.assertRaises(AssertionError):s.variant(b+b,m)
        assert 'epX=before[k]-before[0],epY=colour-epRef;'in s.EACH
        assert 'epN=12.*epSigma*epSigma' in s.CENTRED

    def test_geometry(self):
        def direct(u,v):
            x=u-u.mean(0)
            y=v-v.mean(0)
            return (x*x).sum(),(y*y).sum(),(x*y).sum()
        def shifted(u,v):
            x=u-u[0]
            y=v-v[0]
            a=x.sum(0)
            b=y.sum(0)
            return max(0,(x*x).sum()-.2*(a@a)),max(0,(y*y).sum()-.2*(b@b)),(x*y).sum()-.2*(a@b)
        def weights(u,v):
            np.testing.assert_allclose(shifted(u,v),direct(u,v),rtol=1.e-12,atol=1.e-14)
            a,b,c=shifted(u,v)
            n=12*(.75/255.)**2
            d=max(c,0.)**2/((a+n)*(b+n))
            e=np.clip(1.-(a+b-2*c)/(a+b+2*n),0.,1.)
            assert 0<=d<=1 and 0<=e<=1
            return d,e
        z=np.zeros((5,3))
        assert weights(z,z+.6)==(0.,1.)
        t=np.eye(5,3)*.25
        assert weights(z,t)[0]==0 and 0<weights(z,t)[1]<1
        assert weights(t,.5-t)==(0.,0.)
        assert weights(t,.25+t)[1]==1
        rng=np.random.default_rng(23061)
        for _ in range(100):
            a,b=rng.random((2,5,3))
            np.testing.assert_allclose(weights(a,b),weights(b,a))

    def test_probe(self):
        probe=np.zeros((2,6,2,3),np.uint8)
        on=np.zeros((6,2),bool)
        probe[0,0,1]=[127,134,255]
        on[0,1]=True
        s.observed(probe,on)
        probe[0,0,1,0]=125
        with self.assertRaises(AssertionError):s.observed(probe,on)
        probe[0,0,1,0]=126
        with self.assertRaises(AssertionError):s.observed(probe,on)

    def test_record(self):
        doc=s.read('exposurepair')
        self.assertTrue(verify(doc))
        key='alt/flat/walk60'
        r=doc['records'][key]
        r['profile']['all']['count'][0]+=1
        with self.assertRaises(AssertionError):gates(r,s.read('lightcoherence')['records'][key])


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
