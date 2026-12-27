import unittest
import numpy as np
import cross as x

class Matched(unittest.TestCase):
    def test_boundary(self):
        src,mask=x.c.matched.pattern()
        y,xx=np.ogrid[:320,:320]
        bare=np.broadcast_to(x.stripe.wall(xx,y),src.shape).copy()
        rows=x.phases((src.astype('u1'),bare.astype('u1')))
        self.assertEqual(len(rows),27)
        self.assertEqual(sum(v['n'] for v in rows),58104)
        self.assertEqual(sum(v['mae'] for v in rows),0)
        src[4,22:290,56:64]=[240,190,100]
        event=x.phases((src.astype('u1'),bare.astype('u1')))
        self.assertGreater(event[3]['trail'],0)
        self.assertEqual(event[3]['reverse'],0)
        self.assertEqual(event[3]['t'],4)
        self.assertEqual(sum(t['trail']>0 for t in event),1)
        self.assertEqual(x.summarize(event,rows)['first']['trail']['worse'],1)
        with self.assertRaises(ValueError):x.summarize(event,rows[::-1])

    def test_signed_ratio(self):
        z=x.compare(dict(a=0,b=20),dict(a=4,b=10))
        self.assertIsNone(z['a']['pct'])
        self.assertEqual(z['b']['pct'],-50)
