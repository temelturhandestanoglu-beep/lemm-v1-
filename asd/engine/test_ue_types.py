"""Small offline controls. No real assets or native decoder needed."""
from struct import pack
import unittest

import ue_types as ut
from test_ue_inputs import library


def encoded(rows):
    return pack('<I', len(rows)) + b''.join(
        pack('<I', len(row)) + b''.join(pack('<Q', t) for t in row) for row in rows)


class TypeControls(unittest.TestCase):
    def test_strict_framing(self):
        data = encoded([(42,), (15, 27)])
        self.assertEqual(ut.parse(data, 2), ((42,), (15, 27)))
        for i in range(len(data)):
            with self.assertRaises(ValueError):
                ut.parse(data[:i], 2)
        for bad in (data+b'0', encoded([(1,), ()]), encoded([(1,), (3, 3)]),
                    encoded([(1,), tuple(range(50))]), data[:4]+pack('<I', -1 & 0xffffffff)):
            with self.assertRaises(ValueError):
                ut.parse(bad, 2)
        for size in (0, 1, 3, 1 << 30):
            with self.assertRaises(ValueError):
                ut.parse(data, size)

    def test_unseen_and_shift(self):
        train = ((1,), (2, 3), (4,))
        model = ut.learn((0, 3, 5), train)
        target = ((1,), (2, 3), (5,), (2, 6))
        stages = (0, 3, 5, 3)
        self.assertEqual(ut.compare(model, stages, target), (2, 0, 2))
        self.assertEqual(ut.compare(model, stages, target[1:]+target[:1]), (0, 2, 2))
        self.assertEqual(ut.compare(model, (0,), ((1, 3),)), (0, 1, 0))
        with self.assertRaisesRegex(ValueError, 'conflict'):
            ut.learn((0, 3), ((1,), (1,)))
        with self.assertRaises(ValueError):
            ut.learn((0, 3), ((1,),))
        with self.assertRaises(ValueError):
            ut.compare(model, (0,), train)

    def test_rows_bound_to_validated_archive_order(self):
        raw = library((3,b'pixel'), (0,b'vertex'), (5,b'compute'))
        ids, stages, rows = ut.inventory(raw, encoded([(8,), (4,), (1, 5)]))
        self.assertEqual(stages, (3, 0, 5))
        self.assertEqual(rows, ((8,), (4,), (1, 5)))
        self.assertEqual(len(set(ids)), 3)
        with self.assertRaises(ValueError):
            ut.inventory(raw, encoded([(8,), (4,)]))
        with self.assertRaises(ValueError):
            ut.inventory(raw[:-1], encoded(rows))
        self.assertEqual(ut.paired_maps(raw, [{ids[0],ids[1]}]), 0)
