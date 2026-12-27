import unittest
import rivetmatrix27 as r


class Compare(unittest.TestCase):
    def test_sign(self):
        summary={'mae':.5,'temporal':.32,'chroma':.7}
        ref={'mae':.5,'temporal':.42,'chroma':.6}
        self.assertEqual(r.better(summary,ref),dict(mae=0,temporal=-1,chroma=1))
        with self.assertRaises(ValueError):r.better({**summary,'mae':float('inf')},ref)

    def test_registered(self):
        self.assertEqual(r.names,('rivet','latch','tenon'))
        self.assertNotIn('rb27a',r.m.SERIES)
        self.assertEqual(r.read('selection27')['name'],'filament')


if __name__=='__main__':unittest.main()
