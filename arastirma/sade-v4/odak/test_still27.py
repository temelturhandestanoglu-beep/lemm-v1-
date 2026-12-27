"""Yerleşmiş tek yöntem için kayıt ve olumsuz denetimler."""
import copy
import unittest
import still27 as a
from still27 import verify, np


class Still27(unittest.TestCase):
    def test_identity(self):
        info = a.identity()
        selection, methods = a.read(a.SELECTION), a.read(a.METHOD)
        self.assertEqual(info['name'], methods[-1]['name'])
        self.assertEqual(info['family'], a.FAMILY[selection['name']])
        self.assertEqual(info['binaries']['v.comp'], methods[-1]['source_sha256'])
        self.assertEqual(info['manifest'], a.file_sha(a.METHOD))
        self.assertEqual(len([k for k in info['sources'] if k.endswith('.jpg')]), 9)
        with self.assertRaises(ValueError):
            a.choice(selection, methods[::-1])
        with self.assertRaises(ValueError):
            a.choice(dict(selection, name='echo'), methods)
        selection['rank'].pop(next(iter(a.FAMILY)))
        with self.assertRaises(ValueError):
            a.choice(selection, methods)

    def test_slots(self):
        x = np.array([[0., .7, 1.], [.5, .25, .2]])
        rows = a.w.samples(x, x*.8, x*.6)
        self.assertEqual(rows.shape, (2, 2, 8, 4))
        for slot, r in enumerate(rows):
            np.testing.assert_array_equal(r[:, 0, 3], slot)
            np.testing.assert_array_equal(r[:, 1:3, 3], 0.)
            np.testing.assert_array_equal(r[:, 4], r[:, 5])
            np.testing.assert_array_equal(r[:, 4, :3], r[:, slot+1, :3]-r[:, slot, :3])
            np.testing.assert_array_equal(r[:, 6, 3], 1.)
            np.testing.assert_array_equal(r[:, 7], 0.)

    def test_record(self):
        doc = a.read(a.OUT)
        self.assertTrue(verify(doc))
        for mode in ('raw', 'stored'):
            totals = doc['test'][mode][doc['name']]
            self.assertEqual((totals['tiles'], totals['count']), (288, 3359232))
            for key in ('clip', 'clip8', 'worse', 'changed8'):
                self.assertEqual(totals[key], sum(g[mode][doc['name']][key] for g in doc['groups']))

    def test_tamper(self):
        doc = a.read(a.OUT)
        name = doc['name']
        for field in ('gap', 'age', 'change', 'valid', 'strength'):
            with self.assertRaises(ValueError):
                verify(dict(doc, **{field: -1.}))
        for key in ('history', 'nonzero', 'transfer', 'unequal'):
            changed = copy.deepcopy(doc)
            changed['groups'][0]['checks']['trace'][1][key] += 1
            with self.assertRaises(ValueError):
                verify(changed)
        for key in a.e.FULL:
            changed = copy.deepcopy(doc)
            changed['binaries'][key] = '0'*64
            with self.assertRaises(ValueError):
                verify(changed)
        for mode, field in (('raw', 'clip'), ('stored', 'clip8')):
            changed = copy.deepcopy(doc)
            changed['groups'][0][mode][name][field] += 1
            with self.assertRaises(ValueError):
                verify(changed)
        changed = copy.deepcopy(doc)
        changed['groups'][1]['checks']['slots'][name][1] = '0'*64
        with self.assertRaises(ValueError):
            verify(changed)
        for key in ('tile_N1', 'tile_N3'):
            changed = copy.deepcopy(doc)
            changed['groups'][2]['stored'][name][key][0] += 1.e-5
            with self.assertRaises(ValueError):
                verify(changed)


if __name__ == '__main__':
    unittest.main()
