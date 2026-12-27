"""Aynı on üç bankada ton yollarının ve bit karşılaştırmasının kayıt denetimi."""
import unittest,json,re
import fastpair as f
import numpy as np


def paths(row):
    total=row['all']
    for k,v in row.items():
        assert all(type(x)is int and x>=0 for x in v.values())
        n=v['centres']
        assert n==v['zero']+v['full']+v['same']+v['partial']
        assert v['history']<=n-v['full']
        assert v['moved_only']==v['full']
        assert v['original']==2*n-v['zero']
        assert v['shared']==n+v['partial']
        assert v['original']-v['shared']==v['full']+v['same']
    for key,value in total.items():
        assert value==row['age0'][key]+row['older'][key]


def verify(doc):
    assert doc['sources']==f.input_hashes()
    assert doc['driver']==f.orchard.DEVICE and doc['strength']==3. and doc['limit']==f.LIMIT==.0001
    prior=json.loads(f.orchard.OUT.read_text())
    orig=prior['results']['plum']
    before=json.loads((f.HERE/'evidence/cost-orchard.json').read_text())['plum']
    assert doc['compiler']==prior['compiler']
    assert tuple(doc['records'])==f.BANKS and len(f.BANKS)==13
    assert tuple(doc['kernels'])==f.RUNS
    assert len({v['spirv']for v in doc['kernels'].values()})==4
    assert all(doc['kernels']['original'][k]==orig[k]for k in ('clean','kernel','spirv'))
    assert doc['kernels']['original']['clean']==f.CLEAN
    for name,data in doc['kernels'].items():
        assert data['loops']==int(name in ('shared','trace_new'))
        for k in ('clean','kernel','spirv'):assert re.fullmatch(r'[a-f0-9]{64}',data[k])
    costs=doc['costs']
    for key,value in costs['includes'].items():
        assert f.check.sha(f.check.read(f.ROOT/f.check.FAST.parent/key))==value
    for mode in ('base','perf'):
        a,b=[costs['full'][name][mode]for name in ('original','shared')]
        assert {**a['counts'],'sha256':a['sha256']}==before[mode]
        assert a['sha256']!=b['sha256']
        assert a['bytes']>0 and b['bytes']>0
        assert a['layout']==b['layout']
        assert a['layout']['bindings'] and a['layout']['spec']
        assert a['loops']+1==b['loops']
        for k in ('image_reads','image_writes','barriers'):
            assert a['counts'][k]==b['counts'][k]
    phases=[]
    for key,bank in f.orchard.banks():
        record=doc['records'][key]
        assert record['input_sha256']==prior['sha256'][key]==f.DIGEST(bank.tobytes())
        assert len(record['phases'])==2
        for r,v in zip(bank,record['phases'],strict=True):
            assert v['channels']==3*len(r)
            assert 0<=v['rgb8']<=v['fp16']<=v['different']<=v['channels']
            assert 0<=v['over']<=v['numeric']<=v['different']
            assert (v['over']>0)==(v['peak']>f.LIMIT)
            assert (v['numeric']>0)==(v['peak']>0.)
            assert tuple(v['sha256'])==f.RUNS and all(re.fullmatch(r'[0-9a-f]{64}',h)for h in v['sha256'].values())
            assert (v['different']==0)==(v['sha256']['original']==v['sha256']['shared'])==(v['first']is None)
            if v['different']:
                w=v['first']
                assert 0<=w['index']<len(r) and w['channel']in 'RGB'
                assert w['bits'][0]!=w['bits'][1]
                assert np.array_equal(np.array([w['original'],w['shared']],f.F32).view('u4'),w['bits'])
            paths(v['paths'])
            b,n,u=r[:,1,3],r[:,2,3],r[:,6,3]>=0.
            for mask,label in [(n==0.,'age0'),(n!=0.,'older'),(np.ones(len(r),bool),'all')]:
                p=v['paths'][label]
                assert p['centres']==mask.sum()
                assert p['full']==(mask&(b==1.)).sum()
                assert p['zero']==(mask&(b==0.)).sum()
                assert p['history']==(mask&u&(b<1.)).sum()
            phases.append(v)
        assert record['total']==f.sumrows(record['phases'])
    assert doc['summary']==f.sumrows(phases)
    assert doc['summary']['channels']==prior['summary']['plum']['overall']['channels']==13264080
    return True


class FastPair(unittest.TestCase):
    def test_bits(self):
        old=np.array([[0.,1.,.5]],dtype='f4')
        new=old.copy()
        new[0,0]=-0.
        new[0,1]=np.nextafter(np.float32(1.),np.float32(0.))
        v=f.compare(old,new)
        assert v['different']==2 and v['numeric']==1 and v['over']==v['rgb8']==0
        assert v['first']['bits']==[0,2**31]

    def test_trace(self):
        r=np.zeros((4,8,4),f.F32)
        r[:,1,3]=[0.,.5,.5,1.]
        old=np.array([[1,1,1],[3,1,1],[3,0,1],[3,0,0]],f.F32)
        new=old.copy()
        new[:,0]=[1,1,3,2]
        p=f.inspect_trace(r,old,new)
        paths(p)
        assert p['all']['original']==7 and p['all']['shared']==5
        new[1,0]=3
        with self.assertRaises(AssertionError):f.inspect_trace(r,old,new)

    def test_source(self):
        with self.assertRaises(AssertionError):f.split(f.HEAD+f.END+f.HEAD)
        with self.assertRaises(AssertionError):f.replace('xx','x','z')

    def test_record(self):
        doc=json.loads(f.OUT.read_text())
        self.assertTrue(verify(doc))
        doc['summary']['paths']['all']['shared']+=1
        with self.assertRaises(AssertionError):paths(doc['summary']['paths'])


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
