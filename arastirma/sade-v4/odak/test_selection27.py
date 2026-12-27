import unittest
import selection27 as m


class Choice(unittest.TestCase):
    def test_count_once(self):
        d=m.read('rb26b_matrix')['results']['echo']
        self.assertEqual(m.rank(d),(12,9300,2060,63925))
        d['fringe']['chroma']['percent'].popitem()
        with self.assertRaises(ValueError):m.rank(d)

    def test_count_jumps(self):
        d=m.read('rb26c_matrix')['results']['keel']
        self.assertEqual(m.rank(d),(4,8321,1994,1445))

    def test_stale(self):
        d=m.read('rb26c_matrix')['results']['keel']
        d['fringe']['temporal']['percent']['base/warm_near/offset']=float('nan')
        with self.assertRaises(ValueError):m.rank(d)


if __name__=='__main__':unittest.main()
