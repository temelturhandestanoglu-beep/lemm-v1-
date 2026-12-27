"""Net rengin gerçek FP32 kırılmalarına düştüğünü ve sonuçları denetle."""
import unittest
import crownknot as k
import numpy as np
from test_spectrumparity import verify_slot,verify_totals

p=k.p

def verify(doc):
    ref=k.json.loads(p.OUT.read_text())
    assert doc['inputs']==k.inputs() and doc['driver']==ref['driver']==p.DEVICE
    assert doc['seed']==k.SEED and doc['shape']==list(k.SHAPE) and doc['bank']==k.PIN
    assert k.hashlib.sha256(k.samples().tobytes()).hexdigest()==k.PIN
    assert doc['phase']=='crown' and doc['grouped'] and doc['strength']==3.
    assert doc['gap']==k.GAPS.tolist() and doc['age']==p.AGES.tolist()
    assert doc['change']==p.CHANGES.tolist() and doc['thresholds']==list(p.LEVELS)
    assert doc['limit_rgb8']==.0001 and tuple(doc['results'])==tuple(doc['summary'])==p.NAMES
    for n,r in doc['results'].items():
        for h in ('clean','kernel','spirv'):
            assert r[h]==ref['results'][n][h]
        assert len(r['slots'])==2
        assert doc['summary'][n]==p.band.subtotals(r['slots'])
        for i,row in enumerate(r['slots']):
            verify_slot(row,139968)
            assert tuple(row['knots'])==tuple(str(v)+'/'+s for v in p.LEVELS for s in ('below','exact','above'))
            assert all(z['channels']==34992 for z in row['knots'].values())
            verify_totals(row['knots'],row)
            for tag,total in (('error',row['over_limit']),('fp16',row['fp16']['changed']),('rounded',row['fp16']['rounded_rgb8_changed'])):
                w=row['first_'+tag]
                assert (w is not None)==(total>0)
                if w:
                    assert w['slot']==i and 0<=w['index']<139968 and w['channel']in 'RGB'
                    assert w['error']==abs(w['numpy']-w['vulkan'])*255.
            if n in p.NAMES[1::2]:
                for label,nch in (('gap0',139968),('fresh',93312),('full',46656),('gap1',139968)):
                    assert set(row['pairs'][label])=={'numpy','vulkan'}
                    for rec in row['pairs'][label].values():
                        assert rec['channels']==nch==rec['equal']+rec['different']
                        assert 0<=rec['rgb8']<=rec['fp16']<=rec['different']
                        if label in ('gap1','full'):assert rec['different']==0
    return True


class TestKnot(unittest.TestCase):
    def test_samples(self):
        data=k.samples()
        assert data.shape==(2,139968,8,4)
        assert k.hashlib.sha256(data.tobytes()).hexdigest()==k.PIN
        peak=(abs(data[:,:,2,:3]-data[:,:,0,:3]).max(-1)*255.).reshape(2,4,3,-1)
        target=np.array([3.,9.,24.,56.],dtype=np.float32)
        assert (peak[:,:,0,:]<target[None,:,None]).all()
        assert (peak[:,:,1,:]==target[None,:,None]).all()
        assert (peak[:,:,2,:]>target[None,:,None]).all()
        assert np.array_equal(peak[0],peak[1])
        assert set(data[:,:,6,3].ravel())=={-1.,1.}
        for v in (data[:,:,2,3],data[:,:,1,3]):assert set(v.ravel())=={0.,.5,1.}

    def test_record(self):
        self.assertTrue(verify(k.json.loads(k.OUT.read_text())))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimleri etkinleştir')
    unittest.main()
