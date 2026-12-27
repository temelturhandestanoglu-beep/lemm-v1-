import copy
import unittest

import numpy as np

import audit42 as s


class Audit(unittest.TestCase):
    def test_classification(self):
        for t in s.FRAMES:
            masks = s.masks(t)
            self.assertTrue((sum(masks.values()) == 1).all())
            self.assertEqual(masks['fixed'].sum(), 8*279)
            self.assertEqual(masks['later'].sum(), (t-3)*8*279)
            self.assertEqual(masks['pending'].sum(), (7-t)*8*279)
            self.assertEqual(masks['never'].sum(), 320*320-80*279)
            self.assertTrue(masks['trailing8'][21,32+8*t])
            self.assertTrue(masks['leading8'][299,55+8*t])
            self.assertTrue(masks['never'][300,55+8*t])

    def test_exact_support(self):
        p, n, y = [np.array([[(i&flag)>0,0,0] for i in range(8)],float) for flag in (4,2,1)]
        r = s.relation(p,n,y)
        self.assertEqual(r['pny'], [1]*8)
        self.assertEqual(r['P']['slope'], .5)
        self.assertEqual(r['N-P']['cosine'], 0.)
        self.assertIsNone(s.affinity(np.zeros_like(y),y)['cosine'])
        self.assertEqual(s.affinity(y,-2*y)['slope'], -2.)

    def test_pole_direction_does_not_turn_with_wall(self):
        err = np.broadcast_to([5,-4,2],(5,269,8,3))
        z = s.directional(err, [56,64,72,80,88])
        self.assertEqual(z['change'], [0]*4)
        self.assertEqual(z['reverse_cross'], [0]*4)
        self.assertGreater(np.ptp(z['mean_signed']), 0)

    def test_zero_crossing(self):
        err = np.broadcast_to([3,1,-1],(5,269,8,3)).copy()
        err[2:] *= -1
        z = s.directional(err, [48]*5)
        self.assertEqual(z['reverse_cross'], [0,8*269,0,0])
        self.assertAlmostEqual(z['reverse_mass'][1], z['mean_abs'][1])
        self.assertEqual(z['nonzero_frames_hist'], [0,0,0,0,0,8*269])

    def test_delayed_stripe_delta(self):
        # Strided zero views keep artificial captures small.
        rgb = np.zeros((8,320,320,3), np.uint8)
        plane = np.broadcast_to(np.float16(0), (9,3,320,320,4))
        other = rgb.copy()
        other[5,110,72,1] = 3
        data = {'event':(rgb,plane), 'answer':(other,plane)}
        a = s.track(data, 'answer', 'event', [56,64,72,80,88])
        self.assertEqual(a['after']['pny'], [8607,1,0,0,0,0,0,0])
        self.assertEqual(a['frames'][2]['pny'][1], 1)
        self.assertEqual(a['frames'][1]['pny'][1], 0)
        self.assertIsNone(a['delayed_n']['cosine'])

    def test_outside_peak(self):
        y = np.zeros((320,320,3),np.int16)
        y[60,48,0] = 40
        y[60,71,2] = -2
        n = np.zeros(y.shape[:2],bool)
        n[61,68] = True
        r = s.side_effects(s.masks(4),y,n)
        self.assertEqual(r['outside_peak'], dict(y=60,x=71,delta=[0,0,-2]))
        z = r['groups']['trailing8']
        self.assertEqual([z['n_without_screen'],z['screen_without_n']], [1,1])

    def test_two_processes(self):
        a = dict(rows={},launch={k:1 for k in ('model','binary','protocol','pairs','weight','driver','env','jobs')})
        b = copy.deepcopy(a)
        s.check_trials(a,b)
        b['rows']['event'] = {}
        with self.assertRaises(ValueError):
            s.check_trials(a,b)
        b['rows'].clear()
        b['launch']['weight'] = 2
        with self.assertRaises(ValueError):
            s.check_trials(a,b)

    def test_single_trial_not_a_score(self):
        row = dict(program=s.digest(s.STAGE/'score.py'), verifier=s.digest(s.STAGE/'observe.py'),
                   intervention_frame=3, intervention_area=[48,21,56,300], trials=[{}])
        with self.assertRaises(ValueError):
            s.bind_stage(row,[{}])


if __name__ == '__main__':
    unittest.main()
