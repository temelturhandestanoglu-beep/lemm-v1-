"""Bit yerleşimi, örtüşme, kaynaklar ve çapraz sayım denetimleri."""
import hashlib
import json
import unittest
import numpy as np
import onsettrace as t

c=t.cap


def verify(doc):
    primary,extra=doc['capture'],doc['flat']
    assert doc['strength']==3. and doc['source']==t.sha(t.D/'onsettrace.py')
    assert doc['test']==t.sha(t.D/'test_onsettrace.py')
    assert primary['inputs']==c.inputs() and extra['inputs']==t.flat.inputs()
    assert extra['primary']==hashlib.sha256(json.dumps(primary,indent=1).encode()).hexdigest()
    assert primary['device']==extra['device']==c.DEVICE
    assert primary['frames']==extra['frames']==480 and doc['frames']==960
    assert primary['generated']['cedar/trace.comp']==c.CLEAN
    assert primary['generated']['capture.cpp']==hashlib.sha256(c.harness().encode()).hexdigest()
    assert extra['generated']['reversal.inc']==t.sha(t.D/'../denge/reversal.inc')
    old=t.read('freshtrace')['cases']
    ref=t.read('fitreturn')
    assert primary['binaries']==ref['binaries']
    for k in c.NETS:
        assert primary['generated'][k+'.spv']==ref['generated'][k+'.spv']
    for suffix in ('','_ga'):
        assert len({primary['generated'][page+'/renodx_il_sade'+suffix+'.spv']for page in (*c.PAGES,'cedar')})==5
    assert doc['edges']==t.EDGES and doc['percentiles']==t.QUANTILES and doc['features']==list(t.FEATURES)
    assert tuple(doc['records'])==tuple(n+'/'+k for n in c.NETS for k in t.KEYS)
    assert doc['light']==t.LIGHT
    assert set(doc['overlap'])=={n+'/'+k for n in c.NETS for k in t.KEYS if k!=t.LIGHT}
    for name,record in doc['records'].items():
        net,k=name.split('/',1)
        if k in c.CASES:t.compare_flags(record['flags'],old[name])
        meta=primary if k in c.CASES else extra
        n=meta['networks'][net]['sizes'][k]
        assert n==dict(walk30=11172,walk60=4746,rise=77044)[k.split('/')[1]]
        flags=record['flags']
        for tag in t.ROLES:
            assert len(flags[tag])==6
            for f in flags[tag]:
                assert f['centres']==n and all(0<=a<=b for a,b in zip(f['b0_n1'],f['b0_nplus'],strict=True))
                assert 0<=f['unit_empty']<=f['b0_nplus_empty']<=sum(f['b0_nplus'])
                assert 0<=f['active_slot0']<=sum(f['b0_nplus'])
                if tag=='wall':assert f['b0_n0']==[0,n] and f['b0_nplus']==[0,0]
        f=flags['scene'][0]
        assert f['b0_nplus'][1]==0
        sizes=dict(first=f['b0_nplus'][0],slot0=f['active_slot0'],unit=f['b0_n1'][0],empty=f['b0_nplus_empty'])
        sections=record['sections']
        assert tuple(sections)==t.FILTERS
        for label,row in sections.items():
            if label=='same':assert 0<row['n']<=min(f['unit_empty'],sizes['slot0'])
            else:assert row['n']==sizes[label]>0
            m=row['metrics']
            assert set(row['counts'])==set(t.BINARY)
            assert all(0<=z<=row['n'] for z in row['counts'].values())
            for metric,z in m.items():
                assert len(z['hist'])==len(t.hist_bins(metric))+1 and sum(z['hist'])==row['n']
                assert min(z['hist'])>=0 and len(z['percentiles'])==5
                assert z['lo']-1.e-12<=z['mean']<=z['hi']+1.e-12
                assert np.all(np.diff([z['lo'],*z['percentiles'],z['hi']])>=0.)
            cells=np.array(row['joint'],dtype=int)
            assert cells.shape[1]==len(t.FEATURES)+1 and len({tuple(r)for r in cells[:,:-1]})==len(cells)
            assert np.all(cells[:,-1]>0)
            for i,key in enumerate(t.FEATURES):
                bins=m[key]['hist']
                assert np.bincount(cells[:,i],weights=cells[:,-1],minlength=len(bins)).tolist()==bins
            if k!=t.LIGHT:
                other=doc['records'][net+'/'+t.LIGHT]['sections'][label]
                value=t.overlap(row,other)
                assert doc['overlap'][name][label]==value
                assert 0.<=value['joint']<=min(value['metrics'][m]for m in t.FEATURES)+1.e-12
    assert doc['pooled']==t.pooled(doc['records'])
    return True


class TestOnset(unittest.TestCase):
    def test_layout(self):
        rng=np.random.default_rng(30931)
        x=rng.integers(-16320,16321,(2,6,41,6))
        x[0,0,0]=[-16320,16320,0,1,-1,-256]
        flags=np.zeros_like(x)
        flags[0]=[1,1,1,0,1,0]
        flags[1]=[0,0,1,1,0,0]
        flags[:,1::2,:,-1]=1
        a,b=np.split((x+16384)+(flags<<15),2,axis=-1)
        packet=np.stack([a&255,a>>8,b&255,b>>8]).astype(np.uint8)
        observed,y=t.unpack(packet)
        np.testing.assert_array_equal(flags,observed)
        np.testing.assert_array_equal(y*64.,x)
        packet[:,0,1,0]=255
        with self.assertRaises(AssertionError):t.unpack(packet)

    def test_measures(self):
        a=np.array([[1.,1.,1.,3.,3.,3.],[2.,0.,-1.,-2.,0.,1.]])
        z=t.metrics(np.stack([a,np.zeros_like(a)]))
        np.testing.assert_array_equal(z['opposite'],[0,4])
        np.testing.assert_array_equal(z['reversed'],[False,True])
        np.testing.assert_array_equal(z['sum_chroma'],[0,0])
        np.testing.assert_array_equal(z['energy'],[30,10])
        h=t.describe(z,np.array([True,True]))
        self.assertEqual(t.overlap(h,h)['joint'],1.)

    def test_record(self):
        self.assertTrue(verify(json.loads(t.OUT.read_text())))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
