"""Sönme, tamsayı sınırı ve eski kayıtlara bağlantı."""
import unittest
import numpy as np
import settlement as s


def checks(m,prev,n,xyz):
    name,previous=prev
    raw=previous['scores'][name]['all']
    q=m['steps']
    assert m['sha']==previous['sha'][name]
    for k in ('absolute','squared','chroma'):assert m['ages'][k]==raw[k]
    for k,key in (('movement','movement'),('up','away'),('down','toward')):assert q[k]==raw[key]
    for i in range(6):
        assert len(m['signed'][i])==3 and sum(map(abs,m['signed'][i]))<=raw['absolute'][i]
        for k,v in m['ages'].items():
            assert sum(x[k][i]for x in m['levels'].values())==v[i]
        for tag,part in previous['levels'].items():
            for k in ('absolute','chroma'):
                assert m['levels'][tag][k][i]==sum(part['sums'][k][name][i])
    assert list(m['paths'])==list(previous['paths'])
    for i in range(5):
        for metric,v in q.items():assert sum(x[metric][i]for x in m['paths'].values())==v[i]
        for tag,part in previous['paths'].items():
            values=m['paths'][tag]
            count=sum(part['count'][i])
            at=lambda k:values[k][i]
            assert all(type(v[i])is int and v[i]>=0 for v in values.values())
            assert at('movement')==sum(part['sums']['movement'][name][i])
            assert at('up')==sum(part['sums']['away'][name][i])
            assert sum(at(k)for k in ('unchanged','fade','clear','appear','grow','flip'))==3*count
            assert at('movement')==at('release2')+at('depart2')+at('flip2')
            assert at('fade2')+at('flip')<=at('release2')
            assert at('flip2')>=2*at('flip')
            assert at('fixed2')<=at('movement')
            assert max(at(k)for k in ('rgb1','color1','heldColor1'))<=at('fixed')<=count
            assert at('fixed2')>=4*at('rgb1')
    h=m['history']
    assert h['all']['n']==n and h['all']['first']==m['ages']['residual'][0]
    assert h['all']['end']==m['ages']['residual'][5] and h['all']['endColor1']==m['ages']['color1'][5]
    assert h['frozen']['n']<=min(q['fixed'])
    for k,v in h['all'].items():assert h['frozen'][k]+h['varying'][k]==v
    for g in h.values():
        assert g['monotoneClear']<=g['erased']<=g['first']<=g['ever']<=g['n']
        assert g['lastingColor1']<=g['endColor1']<=g['end'] and g['endRgb1']<=g['end']
    assert len(m['scenarios'])==5
    for i,trial in enumerate(m['scenarios']):
        a,z=trial['all'],trial['endZero']
        assert trial['start']==i+1 and a['n']==n and z['n']==n-h['all']['end']
        assert 0<=trial['outOfRange']<=n and trial['above']+trial['below']<=n
        assert trial['below']<=n-z['n']
        assert a['actual']==sum(raw['movement'][i:])and a['immediate']==raw['squared'][i]
        assert a['actualTrail']==sum(raw['absolute'][i+1:])
        assert a['linear']==sum(trial['linearByStep'])and a['linearTrail']==sum(trial['linearByAge'])
        assert len(trial['linearByStep'])==len(trial['linearByAge'])==5-i
        assert trial['linearByAge'][-1]==0
        for g in (a,z):
            assert g['endpoint']<=g['actual'] and 0<=g['linear']<=g['immediate']
            assert g['immediate']<=g['linear']*(5-i)
        assert z['linear']==z['endpoint']
        if i==4:assert a['linear']==a['immediate']and a['endpoint']==a['actual']
    for key,w in m['witnesses'].items():
        if w is None:
            if key!='maxFixedColor':assert not sum(q[{'maxStep':'movement','maxFlip':'flip2','maxFade':'fade2'}[key]])
            continue
        i=w['age']-2
        assert 0<=i<5 and w['frame']==xyz[w['x'],w['y']]+i+1
        e=np.array(w['signed'])[:,None,:]
        b=np.array(w['reference'])[:,None,:]
        assert e.shape==b.shape==(6,1,3) and (e+b).min()>=0 and (e+b).max()<=255
        d=s.movements(e,b)
        assert all(w['states'][j:j+2]in m['paths']for j in range(5))
        if key=='maxFixedColor':
            assert d['fixed'][i,0] and w['value']==s.peak(s.chroma(e[i+1]-e[i]))[0]
        else:
            field={'maxStep':'movement','maxFlip':'flip2','maxFade':'fade2'}[key]
            assert d[field][i,0]==w['value']<=m['paths'][w['states'][i:i+2]][field][i]


def verify(doc):
    assert doc['sources']==s.sources()
    archive=[s.read(k)for k in s.FILES]
    for k,a in zip(s.FILES,archive,strict=True):
        assert doc['trace'][k]=={n:f['trace']for n,f in a['capture']['files'].items()}
    assert tuple(doc['records'])==tuple(net+'/'+case for net in s.cs.NETS for case in s.cs.CASES)
    for tag,row in doc['records'].items():
        case=tag.split('/',1)[1]
        assert row['n']==s.cs.SIZES[case]and tuple(row['methods'])==s.METHODS
        xy=s.cs.old.coordinates(case)
        xyz={(int(x),int(y)):int(t)for x,y,t in xy}
        assert row['coordinates']==s.cs.wc.digest(xy.astype('<i4')) and len(xyz)==row['n']
        for site in (1,2,3):assert row['marker']==archive[site]['records'][tag]['marker']
        for name,site in zip(s.METHODS,s.SITES,strict=True):
            checks(row['methods'][name],(name,archive[site or 1]['records'][tag]),row['n'],xyz)
    return True


class TestSettlement(unittest.TestCase):
    def test_paths(self):
        for d in range(1,6):
            q=np.arange(-255,256)
            values=s.line(q,d)
            np.testing.assert_array_equal(values[0],q)
            np.testing.assert_array_equal(values[-1],0)
            np.testing.assert_array_equal((np.diff(values,axis=0)**2).sum(0),s.floor(q,d))
            # Bağımsız tam sayım ile en düşük kare maliyeti.
            x=np.arange(-8,9)
            costs=x*x
            for _ in range(d-1):costs=(costs[:,None]+(x[None,:]-x[:,None])**2).min(0)
            np.testing.assert_array_equal(costs,s.floor(x,d))

    def test_events(self):
        e=np.array([5,2,-1,0,0,3])[:,None,None]*np.array([1,0,0])
        b=np.zeros_like(e)+100
        movement=s.movements(e,b)
        self.assertEqual(movement['movement'][:,0].tolist(),[9,9,1,0,9])
        self.assertEqual(movement['fade2'][:,0].tolist(),[9,0,1,0,0])
        self.assertEqual(movement['flip2'][:,0].tolist(),[0,4,0,0,0])
        self.assertEqual(s.history(e,b)['frozen']['returned'],1)
        self.assertEqual(s.scenarios(e,b)[0]['all']['linear'],5)
        b[1]=255
        self.assertEqual(s.scenarios(e,b)[0]['outOfRange'],1)

    def test_record(self):
        doc=s.read('settlement')
        assert verify(doc)
        doc['records']['base/flat/walk30']['methods']['V3']['scenarios'][0]['all']['actual']+=1
        with self.assertRaises(AssertionError):verify(doc)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
