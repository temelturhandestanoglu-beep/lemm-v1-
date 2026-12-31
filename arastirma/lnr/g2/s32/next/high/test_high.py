"""Anonymous captures are not required. Read numeric observations and test rejection."""
import gzip
import hashlib
import json
from pathlib import Path
import unittest

if __package__:
    from . import high_probe as high
else:
    import high_probe as high


class Probe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=Path(__file__).resolve().parent
        cls.data=json.loads(gzip.decompress((root/'c7-high.json.gz').read_bytes()))
        cls.runs={v['mode']+str(v['size'][0]):v for v in cls.data['stages'][1]['runs']}

    def test_only_private(self):
        self.assertNotIn('XDefaultRootWindow',high.PRIVATE)
        self.assertIn('XGetImage(display,info.x11.window',high.PRIVATE)
        self.assertEqual(self.data['final_script'],
                         '11957a64dfcfd6055307d6c410975831ec7bc368a27cffabe8111afb54577754')
        first,second=self.data['stages']
        self.assertEqual(first['build']['spec'],second['build']['spec'])
        self.assertNotEqual(second['build']['executable'],second['build']['installed_binary'])
        self.assertEqual(second['build']['spec']['sha256'],
                         '16623d60e07b49bd64e25b65fc3731ace8408db83860aeb33e6cbde29d894a73')

    def test_wrong_size(self):
        late=self.runs['late1920']
        self.assertFalse(late['all_checked'])
        at=late['samples'][3]
        self.assertEqual((at['width'],at['xw'],at['height'],at['xh']),(1920,320,1080,180))
        self.assertIsNone(at['zp_rgb_max'])
        self.assertEqual(at['overlap_rgb_max'],0)
        self.assertFalse(at['valid'])

    def test_physics_and_fade(self):
        early=self.runs['skip2560']
        self.assertFalse(early['all_checked'])
        self.assertEqual(len(early['large_active_ticks']),1)
        self.assertEqual(early['samples'][0]['max_input'],1)
        self.assertFalse(early['samples'][0]['black'])
        for old in self.data['stages'][0]['runs']:
            if old['mode'] in ('guard','raw'):
                self.assertFalse(old['all_checked'])

    def test_every_capture(self):
        for key in ('recover1920','recover2560','safe1920','safe2560'):
            r=self.runs[key]
            self.assertTrue(r['all_checked'])
            self.assertGreaterEqual(len(r['large_active_ticks']),2)
            self.assertEqual(r['play'],len(r['samples']))
            self.assertIsNone(r['hardware'])
            self.assertIsNone(r['performance'])
            for sample in r['samples']:
                self.assertTrue(sample['valid'] and sample['xy_alpha'] and sample['aligned'])
                self.assertEqual(sample['hashes']['Z'],sample['hashes']['P'])
                if sample['on']:
                    self.assertGreaterEqual(sample['visible_center'],64)
                    self.assertLessEqual(sample['cpu_center_code'],1)
                else:
                    self.assertEqual(sample['hashes']['X'],sample['hashes']['Y'])
            if key.startswith('safe'):
                self.assertEqual(r['first_resumed'],r['samples'][5]['frame'])
                self.assertEqual([s['width'] for s in r['samples']],
                                 [320,320,r['size'][0],r['size'][0],320,320,r['size'][0]])


if __name__=='__main__':
    unittest.main()
