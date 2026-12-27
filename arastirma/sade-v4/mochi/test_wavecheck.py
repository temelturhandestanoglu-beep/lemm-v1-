import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wavecheck as w
import cpu_host as cpu
import mesa32

E = Path(__file__).resolve().parent / 'evidence'
OK = '\n'.join(json.loads((E/'wave40b.json').read_text())['probe1'])


class WaveTest(unittest.TestCase):
    def test_real_logs(self):
        w.validate(OK, 0)
        with self.assertRaises(ValueError):
            w.validate((E/'mesa25-control.txt').read_text(), 0)

    def test_reject_partial(self):
        for bad in [OK.replace('ffffffff','fffffffe'), OK.replace('subgroups=1','subgroups=2'),
                    OK.replace('explicitLayout=1/1/1','explicitLayout=1/1/0'),OK+'\nVUID-x',
                    OK+'\n'+w.PROBE,OK.replace('1024 bits','512 bits')]:
            with self.assertRaises(ValueError):
                w.validate(bad, 0)
        with self.assertRaises(ValueError):
            w.validate(OK,77)

    def test_private_icd(self):
        with tempfile.TemporaryDirectory() as t:
            lab = Path(t)/'lab'
            lab.mkdir()
            f=lab/'lvp'
            f.touch()
            with patch.dict('os.environ', {'LP_NATIVE_VECTOR_WIDTH':'512','MOCHI_BARE':'1','NR_TEST':'x','VK_DRIVER_FILES':'bad'}):
                env=w.environment(lab,f,lab)
            self.assertEqual(env['VK_DRIVER_FILES'], str(lab/'icd.json'))
            self.assertEqual(env['VK_DRIVER_FILES'], env['VK_ICD_FILENAMES'])
            self.assertEqual(env['LP_NATIVE_VECTOR_WIDTH'],'1024')
            self.assertFalse({'NR_TEST','MOCHI_BARE'} & set(env))
            with self.assertRaises(ValueError):
                w.environment(lab,Path(__file__),lab)

    def test_patch_anchors(self):
        with self.assertRaises(ValueError):
            mesa32.modify(mesa32.L+'lp_state_cs.c','void f(){}')
        with self.assertRaises(ValueError):
            cpu.once('repeat repeat', 'repeat', 'ok')

    def test_cpu(self):
        pin=json.loads((E/'cpu40.json').read_text())
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)
            cpu.stage(out)
            for f in ('core/nrvk.hpp','trained.cpp'):
                self.assertEqual(cpu.b.sha(out/f),pin['generated'][f])
            host=(out/'trained.cpp').read_text()
            for text in ['VK_PHYSICAL_DEVICE_TYPE_CPU','VK_DRIVER_ID_MESA_LLVMPIPE',
                         'VK_EXT_PIPELINE_ROBUSTNESS_EXTENSION_NAME','checkWave(gpu);',
                         '!rt.optimized()', '!rt.small_fp8_optimized()', 'network_dispatches>0']:
                self.assertIn(text,host)

if __name__=='__main__':unittest.main()
