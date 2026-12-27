"""Regression guards for 14th-series comparisons recorded after the model lock."""
import unittest
from summary import read,D,sha


class Records(unittest.TestCase):
    def test_set(self):
        names=['basalt','lumen','helium','horizon']
        records=read('parity_nullspace')
        self.assertEqual(list(records['results']),names)
        self.assertEqual(records['limit_rgb8'],.0001)
        for k in ('slots','measured','independent_raw','disabled','dark_motion'):
            self.assertEqual(records['sha256'][k],read('parity_band')['sha256'][k])
        for n,count in zip(names,(2,0,4,0),strict=True):
            self.assertEqual(records['results'][n]['clean'],read('cost-nullspace')[n]['source'])
            r=records['summary'][n]['all']
            self.assertLessEqual(r['max_rgb8'],.0001)
            self.assertEqual(r['rgb8_changed'],count)

    def test_nontrivial_probe(self):
        from test_nullprobe import test_bank
        test_bank()
        doc=read('nullprobe')
        for k,h in doc['inputs'].items():self.assertEqual(sha(D/k),h)
        r=doc['results']
        self.assertEqual(r['P']['trust1_slot0']['all']['new'][-4:],[0,0,1,0])
        self.assertEqual(r['P']['trust1_slot0']['all']['stable'],162196)
        for k in ('P','Q','opposite'):
            self.assertEqual(r[k]['trust1_slot0'],r[k]['trust1_slot1'])
            for slot in (0,1):
                a=r[k]['trust0_slot'+str(slot)]['all']['new']
                self.assertTrue(a[0]>0 and len(set(a))==1)
        self.assertTrue(min(r['Q']['trust1_slot0']['all']['new'])>0)

    def test_projection_rejections(self):
        from projectiontest import verify
        doc=read('projectiontest')
        scores=verify(doc)
        self.assertEqual(scores,doc['summary'])
        self.assertEqual([n for n,r in scores.items()if r['passed']],['lumen'])
        doc['runs']['natural']['totals']['pre'][0]+=1
        with self.assertRaises(AssertionError):verify(doc)

    def test_prior_regions(self):
        old,new=read('energy_band'),read('energy_nullspace')
        for split in ('test','fit'):
            for n,r in old[split]['all']['methods'].items():
                self.assertEqual(new[split]['all']['methods'][n],r)
        row=new['test']['all']['methods']
        for name in ('basalt','lumen','helium','horizon'):
            self.assertGreater(row[name]['N1'],row['V3']['N1'])
