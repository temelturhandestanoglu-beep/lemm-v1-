import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import hardware
import game_deps


class NativeMode(unittest.TestCase):
    def test_unavailable(self):
        with patch('hardware.render_nodes',return_value=[]):
            with self.assertRaises(RuntimeError):hardware.require_native()

    def test_no_screen_capture(self):
        with tempfile.TemporaryDirectory(dir=game_deps.WORK) as parent,patch.dict(os.environ,{
                 'G2_TARGET':'1','G2_CAPTURE':'1','G2_PRIVATE_XVFB':'1'}):
            e=hardware.config(Path(parent)/'local','f',1,1920,1080)
            self.assertNotIn('G2_TARGET',e)
            self.assertNotIn('G2_PRIVATE_XVFB',e)
            self.assertEqual(e['G2_CAPTURE'],'0')
            with self.assertRaises(ValueError):hardware.config(Path(parent)/'probe','f',3,1920,1080)

    def test_incomplete(self):
        with self.assertRaises(ValueError):hardware.validate({'driver':'GL llvmpipe'},1920,1080,1)
        r=dict(driver='mock',counts=dict(resizes=0,missed=0,on=1020,off=1),
               errors=0,steady=dict(unique=1000,seconds=120),resolution=[1920,1080])
        hardware.validate(r,1920,1080,2)
        r['steady']['unique']=999
        with self.assertRaises(ValueError):hardware.validate(r,1920,1080,2)
