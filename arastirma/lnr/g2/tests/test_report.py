import unittest
import report2
import resume
import resolution
import numpy as np


class Evidence(unittest.TestCase):
    def test_tables(self):
        text=report2.render()
        for word in ('0,003873','0,004120','0,033929','0,047730','0,00010610','Ten benzeri','Bitki'):
            self.assertIn(word,text)
        self.assertNotIn('None',text)

    def test_game_evidence(self):
        files=resume.validate_game()
        self.assertEqual(files['fast.g2'],resume.g2.digest(resume.g2.M/'fast.g2'))

    def test_halo(self):
        x=np.arange(73*257*3,dtype='f').reshape(1,257,73,3)
        def fn(a):
            b=np.pad(a,((0,0),(1,1),(0,0),(0,0)),mode='edge')
            return (b[:,2:]+b[:,:-2])*.5
        np.testing.assert_array_equal(resolution.tile(fn,x),fn(x))
        with self.assertRaises(ValueError):resolution.tile(fn,x,65)

    def test_block_unsupported(self):
        self.assertEqual(resolution.ratio([]),{})
        two=[dict(X={'mae':.015},live={'mae':.010}),dict(X={'mae':.05},live={'mae':.052})]
        a=resolution.ratio(two)['X']['mae']
        self.assertEqual(a['n'],2)
        self.assertEqual(a['worst'],1)
        self.assertLess(a['min'],0)

    def test_public_trace(self):
        traces=report2.read('performance.frames.gz')
        data=report2.read('performance.json')
        report2.verify_timings(data,traces)
        key='1920-1-on'
        data[key]['steady']['fps']+=1
        with self.assertRaises(ValueError):
            report2.verify_timings(data,traces)

    def test_missing_repetition(self):
        traces=report2.read('performance.frames.gz')
        data=report2.read('performance.json')
        traces['traces'].pop('2560-3-on')
        with self.assertRaises(ValueError):
            report2.verify_timings(data,traces)
