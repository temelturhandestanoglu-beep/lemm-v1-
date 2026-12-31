"""R15 independently records the 32x32 scene meter over complete RGB input."""
import json
import gzip
from pathlib import Path
import unittest

if __package__:
    from . import high_probe as high
else:
    import high_probe as high


class Meter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads(gzip.decompress(Path(__file__).with_name('r15-high.json.gz').read_bytes()))
        cls.runs=cls.data['runs']

    def test_signed_sources(self):
        data=self.data
        self.assertEqual(data['plan']['script'],high.sha(Path(high.__file__)))
        self.assertEqual(data['plan']['helper'],high.sha(Path(high.global_panel.__file__)))
        self.assertEqual(data['build']['spec']['version'],13)
        self.assertEqual(data['build']['spec']['sha256'],
                         '8ce0d0bdd4617f19978810a449904f4c2373795f934fa4d728ba93a4e2cc96ad')
        self.assertEqual(set(self.runs),{k+str(v) for k,v in data['plan']['trials']})
        self.assertNotEqual(data['build']['installed_binary'],data['build']['executable'])

    def test_full_meter_changes_output(self):
        meter=self.data['build']['global_meter']
        self.assertEqual(meter['original_frame'],[311,233])
        self.assertTrue(meter['responds_to_context'])
        a,b=meter['rows']
        self.assertTrue(a['bitwise_equal'] and b['bitwise_equal'])
        self.assertNotEqual(a['target'],b['target'])
        self.assertNotEqual(a['ratio'],b['ratio'])
        with self.assertRaisesRegex(ValueError,'cropped'):
            high.panel(None,None,None,13)

    def test_fractional_control(self):
        c=self.data['fractional']
        self.assertEqual(c['source'],high.sha(Path(__file__).with_name('verify_meter.py')))
        self.assertTrue(.25<=c['ratio']<=.75)
        self.assertEqual(c['max_error'],0.)
        self.assertGreater(c['cropped_max_error'],.1)
        self.assertEqual(c['changed_pixels'],96*96)

    def test_negative_controls(self):
        bad=self.runs['late1920']
        self.assertFalse(bad['all_checked'])
        self.assertIsNone(bad['samples'][3]['zp_rgb_max'])
        self.assertEqual(bad['samples'][3]['xw'],320)
        self.assertEqual(bad['samples'][3]['width'],1920)
        early=self.runs['skip2560']
        self.assertFalse(early['all_checked'])
        self.assertEqual(len({r['tick'] for r in early['samples'] if r['on']}),1)

    def test_applied_and_recovered(self):
        for key in ('recover1920','recover2560','safe1920','safe2560'):
            run=self.runs[key]
            self.assertTrue(run['all_checked'])
            self.assertEqual(run['play'],len(run['samples']))
            self.assertIsNone(run['hardware'])
            self.assertIsNone(run['performance'])
            if key.startswith('safe'):
                self.assertEqual(run['first_resumed'],run['samples'][5]['frame'])
            for r in run['samples']:
                self.assertTrue(r['valid'] and r['xy_alpha'] and r['aligned'])
                self.assertEqual(r['hashes']['Z'],r['hashes']['P'])
                if r['on']:
                    self.assertTrue(0<=r['scene_ratio']<=1)
                    self.assertGreaterEqual(r['visible_center'],64)
                    self.assertLessEqual(r['cpu_center_code'],1)
                else:
                    self.assertEqual(r['hashes']['X'],r['hashes']['Y'])
