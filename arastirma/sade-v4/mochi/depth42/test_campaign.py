import unittest
import campaign as c

class Protocol(unittest.TestCase):
    def test_pairing(self):
        for k in c.CASES:
            jobs=c.plan(k)
            self.assertEqual(len(jobs),len({j[-1] for j in jobs}))
            for method,power,scene,guide,policy,name in jobs:
                self.assertIn([method,power,'bare' if scene=='stripe' else 'stripe',guide,policy],
                              [z[:-1] for z in jobs])
                self.assertIn(['v3',power,scene,guide,'gain'],[z[:-1] for z in jobs])
    def test_block_identity(self):
        self.assertEqual(c.plan('survey')[0],['v3','3','stripe','normal','gain','eventgain'])
        self.assertEqual(c.plan('survey')[3],['v3','3','bare','normal','full','barefull'])
        self.assertEqual(len(c.plan('survey')),4)
    def test_guides(self):
        self.assertEqual({j[3] for k in c.CASES for j in c.plan(k)},{'normal','none','wrong','gap','inverted'})
    def test_exclusive(self):
        for k in ('fill','noguide'):
            self.assertEqual({j[0] for j in c.plan(k)},{'v3','spar','gauss42','spline42','expand42'})
        self.assertEqual({j[1] for k in c.CASES for j in c.plan(k)},{'1','2','3'})
