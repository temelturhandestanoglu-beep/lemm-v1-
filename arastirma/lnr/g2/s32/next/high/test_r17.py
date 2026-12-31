"""R17 recorded short software-display checks, never hardware acceptance."""
import gzip
import json
from pathlib import Path
import unittest

if __package__:
    from . import high_probe as high
else:
    import high_probe as high


class R17(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.info=json.loads(gzip.decompress(Path(__file__).with_name('r17-high.json.gz').read_bytes()))
        cls.runs=cls.info['runs']

    def test_source(self):
        spec=self.info['build']['spec']
        self.assertEqual(spec['name'],'r17')
        self.assertEqual(spec['version'],13)
        self.assertEqual(spec['sha256'],'db229ea04f367f0a36c6ace9084771f88ab2f4969d32c4a533a33a46c42d2684')
        self.assertEqual(high.sha(Path(high.__file__)),self.info['plan']['script'])
        self.assertEqual(high.sha(Path(high.global_panel.__file__)),self.info['plan']['helper'])
        self.assertEqual(set(self.runs),{k+str(w) for k,w in self.info['plan']['trials']})
        self.assertNotEqual(self.info['build']['installed_binary'],self.info['build']['executable'])

    def test_missing_gray_response_is_retained(self):
        registered=self.info['build']['global_meter']
        self.assertEqual([r['ratio'] for r in registered['rows']],[0.,0.])
        self.assertFalse(registered['responds_to_context'])
        self.assertEqual(self.info['fractional']['reason'],'No fractional mixture')
        self.assertIsNone(self.info['fractional']['ratio'])
        extra=self.info['exploratory']['rows']
        self.assertEqual(len(extra),8)
        self.assertTrue(all(r['bitwise_equal'] for r in extra))
        self.assertTrue(any(0<r['ratio']<1 for r in extra))
        self.assertGreater(len({r['target'] for r in extra}),1)

    def test_measured_failures(self):
        self.assertFalse(self.runs['skip2560']['all_checked'])
        self.assertEqual(len({r['tick'] for r in self.runs['skip2560']['samples'] if r['on']}),1)
        self.assertFalse(self.runs['late1920']['all_checked'])
        bad=self.runs['late1920']['samples'][3]
        self.assertEqual((bad['width'],bad['xw']),(1920,320))
        self.assertIsNone(bad['zp_rgb_max'])

    def test_active_and_resume(self):
        for key in ('recover1920','recover2560','safe1920','safe2560'):
            run=self.runs[key]
            self.assertTrue(run['all_checked'])
            self.assertIsNone(run['hardware'])
            self.assertIsNone(run['performance'])
            if key.startswith('safe'):
                self.assertEqual(run['first_resumed'],run['samples'][5]['frame'])
            self.assertEqual(len(run['samples']),run['play'])
            for r in run['samples']:
                self.assertTrue(r['valid'] and r['xy_alpha'] and r['aligned'])
                self.assertEqual(r['hashes']['Z'],r['hashes']['P'])
                if r['on']:
                    self.assertGreaterEqual(r['visible_center'],64)
                    self.assertLessEqual(r['cpu_center_code'],1)
                    self.assertEqual(r['scene_ratio'],1.)
                else:
                    self.assertEqual(r['hashes']['X'],r['hashes']['Y'])
