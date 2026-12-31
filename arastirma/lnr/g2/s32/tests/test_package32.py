import unittest, tempfile, subprocess
from pathlib import Path
from identity import ROOT, WORK, candidate,parse,pin_header,ORIGINAL
import package32 as pkg

class Registration(unittest.TestCase):
    def test_registry(self):
        c,p=candidate('s32')
        self.assertEqual((c['width'],c['params'],c['sha256']),(32,10243,ORIGINAL))
        with self.assertRaises(ValueError):candidate('../fast')
        with self.assertRaises(ValueError):parse((ROOT/'models/fast.g2').read_bytes())
        with self.assertRaises(ValueError):parse(p.read_bytes()[:-1])
        self.assertIn(ORIGINAL,pin_header(p,'s32'))
    def test_native_pin(self):
        c,p=candidate('s32')
        with tempfile.TemporaryDirectory(dir=ROOT/'.work') as temp:
            d=Path(temp)
            (d/'check.cpp').write_text(pin_header(p,'s32')+'\nint main(int n,char**v){try{require_model(v[1]);return 0;} catch(...){return 42;}}')
            subprocess.run(['g++','-std=c++17',d/'check.cpp','-o',d/'check'],check=True)
            for name,code in [('s32.g2',0),('fast.g2',42),('s8.g2',42),('none',42)]:
                self.assertEqual(subprocess.call([d/'check',p.parent/name]),code)
    def test_presentation(self):
        info=pkg.read(ROOT/'s32/evidence/wrong-model.json')
        with self.assertRaises(ValueError):pkg.check_presentation(info,ORIGINAL)
        valid=pkg.read(ROOT/'s32/evidence/direct.json')
        pkg.check_presentation(valid,ORIGINAL)
        for field in ('screen_max','off_max','errors'):
            with self.assertRaises(ValueError):pkg.check_presentation(dict(valid,**{field:34}),ORIGINAL)
        for field,value in [('expected_max',34),('corrected_visible',0),('model','0'*64)]:
            forged=dict(valid,samples=[dict(r,**{field:value}) if r['active'] else r for r in valid['samples']])
            with self.assertRaises(ValueError):pkg.check_presentation(forged,ORIGINAL)
