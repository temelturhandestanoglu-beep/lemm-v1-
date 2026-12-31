"""Perturb only in-memory copies. No examination data is read."""
import unittest,copy
import audit_gm as a
import drive,records
from pathlib import Path
G=a.G

class Evidence(unittest.TestCase):
    def test_cost_identity(self):
        p=a.read(G/'live/D16pilot.json.gz')
        pin=a.read(G/'candidate.json')
        keys=(pin['spec']['sha256'],pin['linux'],pin['shader'])
        timed=records.timing(p,*keys)
        self.assertTrue(timed['full']['advancing']>0)
        for i in range(3):
            wrong=list(keys)
            wrong[i]='0'*64
            with self.assertRaises(ValueError):records.timing(p,*wrong)
        p['modes'][0]['rows'][-1][4]+=1
        with self.assertRaises(ValueError):records.timing(p,*keys)

    def test_swapped_followup(self):
        doc=a.read(G/'live/D37.json.gz')
        correct=G/'models/D37.lnr'
        with self.assertRaises(ValueError):drive.results(doc,G/'models/D38.lnr')
        self.assertFalse(drive.results(doc,correct)['accepted'])
        doc['matches'][0]['geo']['mismatch_D']=1
        self.assertGreater(len(drive.results(doc,correct)['mismatches']),0)
        doc['matches'].pop()
        with self.assertRaises(ValueError):drive.results(doc,correct)

    def test_program(self):
        import bindings
        candidate=a.read(G/'candidate.json')
        candidate['shader']='a'*64
        with self.assertRaises(ValueError):bindings.context(candidate)

    def test_bank_separation(self):
        d=a.read(G/'experiments/lineage.json')
        def lineage(part):return {x['identity'] for x in d[part]['families']}
        self.assertEqual((len(lineage('train')),len(lineage('dev'))),(40,20))
        self.assertFalse(lineage('train')&lineage('dev'))
        from frontier import frozen
        data=frozen('D37')['recipe']['source']['matched']['pairs']
        self.assertEqual(len(data),8)
        self.assertEqual({r['level'] for r in data[:4]},{r['level'] for r in data[4:]})
        opened={r['level'] for tail in ('paired','stone')
                for r in a.read(G/'live'/f'D37{tail}.json.gz')['rows']}
        self.assertFalse(opened&{r['level'] for r in data})
        self.assertTrue(all(min(r['valid'])>=64 for r in data))

    def test_progression(self):
        rows=a.read(G/'experiments/queue.json')
        for u,v in [('one1','one2'),('oneA','oneB'),('oneD','oneE')]:
            self.assertEqual(len(rows[u]['jobs']),1)
            self.assertEqual(len(rows[v]['jobs']),1)
            self.assertNotEqual(rows[u]['jobs'][0]['model'],rows[v]['jobs'][0]['model'])
