"""Duvar taşıması ölçümünün dosya, yuva, hata ve pencere denetimleri."""
import json,re,unittest
import numpy as np
import wallcontrast as s
from test_stillpair import compare_rows


def capture(doc):
    assert doc['frames']==s.FRAMES==768 and doc['strength']==3.
    assert doc['sources']==s.sources() and doc['sources']['evidence/surface_orchard.json']==s.PRIOR
    assert doc['sources']['WALLCONTRAST-PLAN.md']=='13f3ee00ab6a32c37b3c2912362759db048ae46484deaa422a6140d8e6f4a5ee'
    m=doc['capture']
    assert m['device']==s.old.DEVICE and set(m['files'])==set(s.NETS)
    assert m['sources']==s.capture.sources() and m['generated']
    assert re.fullmatch(r'[0-9a-f]{64}',m['host'])
    assert m['compiler']==s.read('surface_orchard')['capture']['compiler']
    for row in m['files'].values():
        assert set(row)=={'trace','log'} and all(re.fullmatch(r'[0-9a-f]{64}',v)for v in row.values())
    h=m['generated']
    archived=s.read('surface_orchard')['capture']['generated']
    common={k for k in archived if k.endswith('.inc')}|{name+'.spv'for name in s.NETS}
    shader={k[5:]for k in archived if k.startswith('plum/')}
    assert set(h)==common|{'surface.cpp'}|{m+'/'+k for k in shader for m in s.METHODS}
    assert all(re.fullmatch(r'[0-9a-f]{64}',v)for v in h.values())
    for k in common:assert h[k]==archived[k]
    for file in shader:
        ref='plum/'+file
        assert h[ref]==archived[ref]
        unique=file in ('v.comp','renodx_il_sade.spv','renodx_il_sade_ga.spv')
        assert len({h[m+'/'+file]for m in s.METHODS})==(4 if unique else 1)


def stages(row,previous,lines,case):
    n=row['n']
    assert n==s.SIZES[case] and row['wall']==previous['wall']
    assert tuple(row['scores'])==tuple(row['sha'])==tuple(row['means'])==s.NAMES
    assert re.fullmatch(r'[a-f0-9]{64}',row['marker'])
    assert tuple(row['changes'])==s.METHODS[1:]
    assert len(row['by_slot'])==6 and all(sum(pair)==q for pair,q in zip(row['by_slot'],row['wall'],strict=True))
    for k,h in row['sha'].items():
        assert re.fullmatch(r'[a-f0-9]{64}',h)
        score=row['scores'][k]
        assert s.old.means(score['all'],n)==row['means'][k]
        if k in s.NAMES[:3]:
            assert h==previous['sha'][k] and score['peak']==previous['peak'][k]
            for name,v in previous['scores'][k]['all'].items():assert v==score['all'][name]
        else:
            c=row['changes'][k]
            assert c['outside']==c['control']==c['control_total']==0
            assert bool(sum(c['channels']))==(h!=row['sha']['plum'])
            assert c['scene_total']==c['residual_total']>=sum(c['channels'])
            assert len(c['by_slot'])==len(c['channels'])==len(c['pixels'])==6
            for i,pair in enumerate(c['by_slot']):
                assert sum(pair)==c['pixels'][i]<=c['channels'][i]<=3*sum(pair)
                assert all(0<=a<=b for a,b in zip(pair,row['by_slot'][i],strict=True))
            a=list(map(float,lines[case,k,'AROW'].split()[4:]))
            for i,key in enumerate(('scene_total','control_total','residual_total'),16):
                assert abs(c[key]/(18*n)-a[i])<1.e-10
    tr=row['transitions']
    assert tuple(tr)==s.TAGS
    for tag,section in tr.items():
        old=[v for t,v in previous['transitions'].items()if ''.join('1' if x=='2'else '0'for x in t)==tag]
        assert [sum(z['count'][i]for z in old)for i in range(5)]==section['count']
        for m in s.NAMES[:3]:
            assert [sum(z['sse'][m][i]for z in old)for i in range(5)]==row['scores'][m]['transitions'][tag]['movement']
    for pair in ('V3/plum','aspen/plum'):
        rec=row['contrasts'][pair]
        for key in ('worst','worst_step'):
            for size in ('pixel','patch'):
                for field,num in previous['contrasts'][pair][key][size].items():
                    assert rec[key][size][field]==num
        patch=rec['worst_step']['patch']
        assert patch['active']==previous['windows'][pair]['wall']
        for name in s.NAMES[:3]:assert patch['scores'][name]==previous['windows'][pair]['sse'][name]
    for i in range(5):
        assert sum(x['count'][i]for x in tr.values())==n
        for j in (0,1):
            assert sum(x['count'][i]for t,x in tr.items()if t[j]=='1')==row['wall'][i+j]
            for slot in (0,1):
                assert sum(x['phases'][slot]['count'][i]for t,x in tr.items()if t[j]=='1')==row['by_slot'][i+j][slot if j else 1-slot]
        for t,part in tr.items():
            z=part['phases']
            assert len(z)==2 and sum(q['count'][i]for q in z)==part['count'][i]
            for name in s.NAMES:
                assert sum(q['sse'][name][i]for q in z)==row['scores'][name]['transitions'][t]['movement'][i]
            for q in z:
                assert 0<=q['count'][i]<=part['count'][i]
                assert all(type(vals[i])is int and vals[i]>=0 for vals in q['sse'].values())
                if not q['count'][i]:assert not any(vals[i]for vals in q['sse'].values())
                if t=='00':assert len({q['sse'][m][i]for m in s.METHODS})==1


def verify_contrasts(row,case):
    xyz=s.old.coordinates(case)
    times={(int(x),int(y)):int(t)for x,y,t in xyz}
    n=row['n']
    assert len(times)==n
    assert tuple(row['contrasts'])==tuple(a+'/'+b for a,b in s.COMPARE)
    for pair,record in row['contrasts'].items():
        a,b=pair.split('/')
        for key in ('absolute','movement','chroma','away'):
            step=key in ('movement','away')
            t=record[key]
            assert set(t)==(set(s.TAGS)if step else {'on','off'})
            for i in range(5 if step else 6):
                assert sum(v['n'][i]for v in t.values())==n
                total=lambda name:row['scores'][name]['all'][key][i]
                assert sum(v['positive'][i]-v['negative'][i]for v in t.values())==total(b)-total(a)
                for label,v in t.items():
                    count=v['n'][i]
                    assert all(type(values[i])is int and values[i]>=0 for values in v.values())
                    assert v['worse'][i]+v['better'][i]<=count
                    assert v['positive'][i]>=v['worse'][i] and v['negative'][i]>=v['better'][i]
                    if step:
                        assert count==row['transitions'][label]['count'][i]
                        metric=lambda name:row['scores'][name]['transitions'][label][key][i]
                        assert metric(b)-metric(a)==v['positive'][i]-v['negative'][i]
                    if label=='on':assert count==row['wall'][i]
                    if a in s.METHODS and label in ('00','off'):
                        assert v['negative'][i]==v['positive'][i]==0
        for label in ('worst','worst_step','worst_chroma'):
            peak=record[label]
            assert peak['patch']['delta']<=25*peak['pixel']['delta']
            step=label=='worst_step'
            for size,z in peak.items():
                x,y,age=z['x'],z['y'],z['age']
                j=age-1
                assert int(step)<=j<6 and z['frame']==times[x,y]+j
                assert z['slot']==z['frame']%2
                assert len(z['active'])==1+int(step)
                assert set(z['scores'])==set(s.NAMES)and min(z['scores'].values())>=0
                assert z['scores'][b]-z['scores'][a]==z['delta']
                for l,r in s.COMPARE:
                    assert z['scores'][r]-z['scores'][l]<=row['contrasts'][l+'/'+r][label][size]['delta']
                if size=='patch':
                    assert all(times[u,v]==times[x,y]for u in range(x-2,x+3)for v in range(y-2,y+3))
                    assert all(0<=p<=25 for p in z['active'])
                    continue
                w=row['spots'][f'{x}/{y}']
                assert w['start']==times[x,y] and w['wall'][j-int(step):j+1]==z['active']
                for u in range(6):
                    assert w['slot'][u]==(times[x,y]+u)%2
                    if not w['wall'][u]:
                        assert all(w['signed'][m][u]==w['signed']['plum'][u]for m in s.METHODS)
                for method,e in w['signed'].items():
                    err=np.array(e)
                    assert err.shape==(6,3)and abs(err).max()<=255
                    if step:actual=((err[j]-err[j-1])**2).sum()
                    elif label=='worst':actual=abs(err[j]).sum()
                    else:actual=((err[j,[0,2]]-err[j,1])**2).sum()
                    assert z['scores'][method]==actual


def verify(doc):
    capture(doc)
    prior=s.read('surface_orchard')
    assert tuple(doc['records'])==tuple(n+'/'+c for n in s.NETS for c in s.CASES)
    assert tuple(doc['log'])==s.NETS
    for net,lines in doc['log'].items():
        assert len(lines)==48
        rows=s.rowmap(net,lines,prior)
        for case in s.CASES:
            key=net+'/'+case
            row=doc['records'][key]
            compare_rows(case,row,rows)
            stages(row,prior['records'][key],rows,case)
            verify_contrasts(row,case)
    return True


class WallContrast(unittest.TestCase):
    def test_blocks(self):
        data=np.empty(36*4*sum(s.SIZES.values()),np.uint8)
        for i,(case,block)in enumerate(s.unpack(data)):
            assert case==s.CASES[i]and block.shape==(4,2,6,s.SIZES[case],3)
            for j,v in enumerate(block):v.fill(4*i+j)
        self.assertEqual(data[0],0)
        self.assertEqual(data[-1],15)
        with self.assertRaises(AssertionError):list(s.unpack(data[:-1]))

    def test_signed(self):
        p=np.zeros((2,6,3,3),np.uint8)
        p[0,:,0,0]=[1,0,3,1,10,0]
        p[1,:,0,0]=[0,1,0,1,0,255]
        v=s.sp.fields(p)
        self.assertEqual(v['movement'][:,0].tolist(),[4,16,9,100,70225])
        self.assertEqual(v['away'][:,0].tolist(),[1,3,0,10,255])

    def test_flags(self):
        w=np.array([[0,0],[1,0],[1,1],[0,1],[0,0],[1,1]],bool)
        t=s.sp.stage(w)
        self.assertEqual([int(t[m].sum())for m in ('00','01','10','11')],[2,4,2,2])

    def test_stored(self):
        record=s.read('wallcontrast')
        assert verify(record)
        row=record['records']['alt/flat/walk60']
        row['contrasts']['plum/phase']['movement']['10']['positive'][0]+=1
        with self.assertRaises(AssertionError):verify_contrasts(row,'flat/walk60')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
