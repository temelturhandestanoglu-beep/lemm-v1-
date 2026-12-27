"""Üç ortam karşılaştırması, ilk ret ve eksik örneklerin denetlenmesi."""
from copy import deepcopy
from collections import Counter
import unittest
import lavastudy as s


def verify(doc):
    assert s.verify(doc)
    original=s.read('returnreplay')
    for net,expected in zip(s.NETS,((8,16,1),(12,21,2)),strict=True):
        local,replay=doc['rows'][net]
        # Arşivlenen ikinci koşunun 88 satırına ham günlükten sekiz ters yön satırı eklenir.
        kept=[row for row in local['rows']if not row.startswith('RROW ')]
        assert len(kept)==88 and sorted(kept)==sorted(original['log'][net][:-1])
        for rows in (local['rows'],replay['rows']):
            assert Counter(v.split()[0]for v in rows)=={'AAGE':44,'AROW':44,'RROW':8}
        changes=doc['comparisons'][net]['prior_ci']
        assert tuple(sum(k.endswith('/'+method)for k in changes)for method in ('V3','larch'))==expected[:2]
        assert sum(k.startswith('RROW/')for k in changes)==expected[2]
    return True


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=s.read('lavastudy')

    def test_record(self):
        self.assertTrue(verify(self.doc))

    def test_rows(self):
        for rows in self.doc['rows'].values():
            for row in rows:
                with self.assertRaises(AssertionError):s.lines(row['rows'][:-1])
                with self.assertRaises(AssertionError):s.lines(row['rows']+[row['rows'][0]])

    def test_reject_old_driver(self):
        trial=deepcopy(self.doc)
        a,b=trial['rows']['base']
        b['rows']=a['rows']
        trial['comparisons']=s.analyse(trial)
        self.assertEqual(len(trial['comparisons']['base']['driver_ci']),24)
        with self.assertRaises(AssertionError):s.verify(trial)

    def test_spv(self):
        trial=deepcopy(self.doc)
        trial['spv_rebuild']['alt.spv']='0'*64
        with self.assertRaises(AssertionError):s.verify(trial)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimleri etkinleştir')
    unittest.main()
