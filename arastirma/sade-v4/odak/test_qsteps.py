"""Q adımı için kesirler, kapalı sınır, kutu ve özdeşlik tanıkları."""
import json
import unittest
import numpy as np
import qsteps as q


class TestSteps(unittest.TestCase):
    def test_signed_round(self):
        x=np.array([0,0,0])
        a=np.array([[0,2,4],[0,6,12],[0,7,12]])
        np.testing.assert_array_equal(q.target(x,a,1024),[[0,1],[-1,2],[-2,1]])
        for gain in q.GAINS:
            c=q.rows(1)
            f=q.cell.opp(q.X4/4.)
            ref=f+(gain/1024.)*(q.cell.opp(c/4.)-f)
            np.testing.assert_array_equal(q.target(q.X4,c,gain),q.cell.nearest(ref))

    def test_telescope(self):
        for n in (1,8,9,10,11,254,255):
            for g in q.GAINS:
                phase=np.arange(4096)[:,None]
                values=(phase+4*g*np.arange(n+1))//4096
                steps=np.diff(values)
                self.assertTrue(np.isin(steps,[1,2]).all())
                twos=(steps==2).sum(1)
                self.assertEqual(q.envelope(g,n),[int(twos.min()),int(twos.max())])

    def test_translation(self):
        # Sınıf indirgemesi olmadan rastgele üçlüler ve bütün kritik kesirler.
        rng=np.random.default_rng(1907)
        z=rng.integers(0,1021,size=(18000,3))
        z[:64]=np.indices((4,4,4)).reshape(3,-1).T*1+1017
        a,b,u,v=[arr[z] for arr in q.legal()]
        want=q.target(q.X4,z,1024)
        orig=q.cell.joint(z/4.,u,v,want)
        shift=z//4
        reduced=q.cell.joint(z%4/4.,u-shift,v-shift,want-q.cell.opp(shift))
        np.testing.assert_array_equal(orig,shift+reduced)
        np.testing.assert_array_equal(q.cell.encode(q.cell.carry(z/1020.,orig,a,b)),orig)

    def test_exact_examples(self):
        a,b,c,d=q.witnesses()
        self.assertEqual([a['target'],b['target']],[[-253,-253],[-254,-254]])
        self.assertEqual([a['joint'],b['joint']],[[0,253,0],[0,255,0]])
        self.assertEqual([c['identity'][0],d['identity'][0]],[3,5])
        self.assertEqual([c['joint'][0],d['joint'][0]],[4,5])

    def test_scalar(self):
        report=q.scalar()
        self.assertEqual(report['direct_up']['identity_changes'],127)
        self.assertEqual(report['direct_up']['counts'],[0,1017,0])
        self.assertEqual(report['direct_even']['counts'],[127,763,127])
        self.assertEqual(report['half_even']['counts'],[20,976,21])
        for r in report.values():
            self.assertEqual(r['unreachable'],0)
            self.assertEqual(sum(r['counts']),1017)
            self.assertTrue(all((j%4)==2 for j in r['starts_quarters']))

    def test_record(self):
        data=json.loads(q.OUT.read_text())
        self.assertTrue(q.verify(data))
        row=data['gain_one']
        self.assertEqual(row['directed'],6*1017*1021**2)
        self.assertEqual(row['axes']['R'],row['axes']['B'])
        self.assertGreater(row['directed_over'],0)
        for bank in data['bank'].values():
            for counts in bank.values():
                self.assertEqual(counts['joint_over'],counts['target_over']+counts['added']-counts['removed'])


if __name__=='__main__':
    unittest.main()
