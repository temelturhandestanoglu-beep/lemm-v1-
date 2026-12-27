"""İki yuvada sabit merkez, kol işaretleri ve JPEG denetimleri."""
import copy
import unittest
import numpy as np
import echostill26 as e


def verify(doc):
    if not __debug__:
        raise RuntimeError('Denetimler açık olmalı')
    prior = e.read('evidence/witnessstill25.json')
    local = e.read('evidence/local26stats.json')
    assert doc['driver'] == e.vk.orchard.DEVICE
    assert doc['grouped'] and doc['valid'] and doc['slots'] == 2
    assert doc['gap'] == doc['age'] == doc['change'] == 0
    assert doc['network_calls'] == 0 and doc['strength'] == 3.
    expected = {k: h for k, h in prior['sources'].items() if k != 'witness/v.comp'}
    expected.update(e.PINS)
    expected.update({k: local['sources'][k] for k in e.GENERATORS})
    expected.update({k: e.sha((e.D/k).read_bytes()) for k in e.EXTRA})
    old = {k: local['capture']['sources'][k] for k in e.RETIRED}
    expected.update({path: old[k] for k, path in e.RETIRED.items()})
    expected.update(e.CURRENT)
    assert all(old[k] == local['sources'][k] and old[k] != e.CURRENT[k] for k in e.RETIRED)
    artifacts = {f: local['capture']['generated']['echo/'+f] for f in e.FULL}
    assert doc['generations'] == dict(previous=old, current=e.CURRENT, original=artifacts,
                                      fixed=artifacts, regenerated=artifacts['v.comp'])
    expected['echo/v.comp'] = e.SHADERS['echo']
    assert doc['sources'] == expected
    for key, pin in expected.items():
        if key.endswith('.jpg'):
            assert e.read('../koruma/pins.json')[key] == pin
        elif key.endswith('/v.comp'):
            assert local['capture']['generated'][key] == pin
        else:
            assert e.sha((e.D/key).read_bytes()) == pin

    baseline = prior['shader']['plum']
    kernels = doc['shader']
    assert kernels['plum'] == baseline
    assert kernels['echo'] == dict(baseline, clean=e.SHADERS['echo'])
    assert kernels['trace'] == dict(kernel='4fa2084b928d5e5702dab17a02462cdbca7aa5c46352a703aff40751909ee2ad',
                                    spirv='2244410b095af6196d9e4b68b92a80d5a3a4f276d013ffbb77f318e0d4fd1df7')
    n = 32*108**2
    flags = np.zeros((n, 3), dtype='<f4')
    flags[:, 0] = 1.
    expected_slot = dict(samples=n, history=n, transfer=0, unequal=0, nonzero=0, sha256=e.sha(flags))
    groups = doc['groups']
    assert [(g['style'], g['phase']) for g in groups] == [(s, p) for s in e.s.STYLES for p in e.w.PHASES]
    for g, prev in zip(groups, prior['groups'], strict=True):
        assert g['ids'] == prev['ids'] and len(g['ids']) == 32
        z, old = g['checks'], prev['checks']
        assert z['trace'] == [expected_slot]*2
        assert z['input_sha256'] == old['input_sha256'] and z['slots_identical']
        assert set(z['slots']) == set(e.SHADERS)
        assert z['slots']['echo'] == z['slots']['plum'] == old['slots']['witness']
        assert len(set(z['slots']['echo'])) == 1 and len(z['slots']['echo']) == 2
        assert z['echo_vs_cpu'] == old['witness_vs_cpu']
        assert z['echo_vs_plum'] == dict(channels=n*3, peak=0., over=0, half=0, byte=0)
        for mode in ('raw', 'stored'):
            for name in ('V3', 'cpu_plum', 'plum', 'echo'):
                data = g[mode][name]
                assert data == prev[mode]['witness' if name == 'echo' else name]
                assert data['count'] == n
                for metric, field in (('N1', 'worse_N1'), ('N3', 'worse_ids')):
                    values = np.array(data['tile_'+metric])
                    base = np.array(g[mode]['V3']['tile_'+metric])
                    assert values.shape == (32,) and abs(np.sqrt(np.mean(values**2))-data[metric]) < 1.e-10
                    assert np.array(g['ids'])[values**2 > base**2+1.e-9].tolist() == data[field]
    against_cpu = [g['checks']['echo_vs_cpu'] for g in groups]
    assert [sum(t[k] for t in against_cpu) for k in ('channels', 'over', 'half', 'byte')] == [10077696, 0, 938, 19]
    assert max(t['peak'] for t in against_cpu) == 2.8313078446751128e-05
    for mode in ('raw', 'stored'):
        assert e.w.aggregate(groups, mode) == doc['test'][mode]
        assert doc['test'][mode]['echo'] == prior['test'][mode]['witness']
        assert doc['test'][mode]['V3'] == prior['test'][mode]['V3']
    return True


class EchoStill(unittest.TestCase):
    def test_record(self):
        self.assertTrue(verify(e.read('evidence/echostill26.json')))

    def test_reject_changes(self):
        doc = e.read('evidence/echostill26.json')
        for key in ('history', 'transfer', 'nonzero'):
            d = copy.deepcopy(doc)
            d['groups'][0]['checks']['trace'][1][key] += 1
            with self.assertRaises(AssertionError):
                verify(d)
        doc['groups'][0]['stored']['echo']['tile_N3'][0] += 1.e-5
        with self.assertRaises(AssertionError):
            verify(doc)

    def test_reject_swapped_or_changed_files(self):
        original = e.read('evidence/echostill26.json')
        for era, files in (('previous', e.RETIRED), ('current', e.CURRENT),
                           ('original', e.FULL), ('fixed', e.FULL)):
            for key in files:
                doc = copy.deepcopy(original)
                doc['generations'][era][key] = '0'*64
                with self.assertRaises(AssertionError):
                    verify(doc)

    def test_sample_contract(self):
        x = np.array([[.5, .75, 1.], [0., .25, .125]])
        pairs = e.w.samples(x, x*.7, x*.5)
        self.assertEqual(pairs.shape, (2, 2, 8, 4))
        for slot, rows in enumerate(pairs):
            np.testing.assert_array_equal(rows[:, 0, 3], slot)
            np.testing.assert_array_equal(rows[:, 1:3, 3], 0)
            np.testing.assert_array_equal(rows[:, 4], rows[:, 5])
            np.testing.assert_array_equal(rows[:, 4, :3], rows[:, slot+1, :3]-rows[:, slot, :3])
            np.testing.assert_array_equal(rows[:, 6, 3], 1)
            np.testing.assert_array_equal(rows[:, 7], 0)


if __name__ == '__main__':
    unittest.main()
