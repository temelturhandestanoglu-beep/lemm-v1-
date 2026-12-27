"""Kontrollerin maliyet ve kaynak denetimi, geçici yakalama olmadan da çalışır."""
import unittest
import phasecost as s


class TestPhaseCost(unittest.TestCase):
    def test_output(self):
        self.assertEqual(s.output('phasecost.json'),s.output('phasecost'))
        for bad in ('','..','../x','/tmp/x','a/b','x.json.json'):
            with self.assertRaises(ValueError):s.output(bad)

    def test_pin(self):
        with self.assertRaises(AssertionError):s.input_pins({'phasecost.py':'0'*64})
        with self.assertRaises(AssertionError):s.input_pins({'/tmp/x':'1'*64})

    def test_saved(self):
        doc=s.read('phasecost')
        self.assertTrue(s.verify(doc))
        for name,cost in zip(s.CONTROLS,(10754,11161,11192),strict=True):
            info=doc['records'][name]['modes']['perf']['counts']
            self.assertEqual(info['math'],cost)
            self.assertEqual([info[k]for k in s.FIELDS[1:4]],[674,131,15])
        doc['records']['variance']['modes']['base']['sha256']='f'*64
        with self.assertRaises(AssertionError):s.verify(doc)

    def test_corruption(self):
        for field in ('math','source','layout'):
            d=s.read('phasecost')
            rec=d['records']['bridge']
            if field=='math':rec['modes']['perf']['counts'][field]+=1
            if field=='source':rec['source']='2'*64
            if field=='layout':rec['modes']['base']['layout']['spec'].pop()
            with self.assertRaises(AssertionError):s.verify(d)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
