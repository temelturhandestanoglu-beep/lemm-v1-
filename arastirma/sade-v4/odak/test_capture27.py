import unittest
import capture27 as c


class List(unittest.TestCase):
    def test_frozen(self):
        plan={'name':'y0','manifest':'h','rank':{'y'+str(k):[k,1,2,3]for k in range(12)}}
        rows=[{'name':v}for v in ('V3','aspen','plum','variance','bridge','witness','echo','y0')]
        c.verify_list(plan,rows,'h')
        with self.assertRaises(ValueError):c.verify_list(plan,rows,'g')
        with self.assertRaises(ValueError):c.verify_list(plan,rows[:-1],'h')
        with self.assertRaises(ValueError):c.verify_list(dict(plan,name='y1'),rows[:-1]+[dict(name='y1')],'h')
        with self.assertRaises(ValueError):c.verify_list(plan,rows+[dict(name='y1')],'h')
if __name__=='__main__':unittest.main()
