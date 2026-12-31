import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch

import game_fit
import game_deps


class Restart(unittest.TestCase):
    def test_same_steps_and_input(self):
        torch.set_num_threads(1)
        x=np.random.default_rng(135).random((6,26,26,3),dtype='f')
        a=np.ones(x.shape[:-1],bool)
        data=[(x,.98*x,a,~a)]
        with tempfile.TemporaryDirectory(dir=game_deps.WORK) as work:
            root=Path(work)
            def run(path,identity='local',**kw):
                return game_fit.train(data,data,identity,391,root/path,steps=8,**kw)
            self.assertEqual(run('test',stop=3)['paused'],3)
            stage=torch.load(root/'test/last.pt',map_location='cpu',weights_only=True)
            self.assertEqual(stage['step'],3)
            self.assertTrue(stage['opt']['state'])
            with self.assertRaises(ValueError):
                run('test','changed',resume=True)
            resumed=run('test',resume=True)
            whole=run('whole')
            for key in ('best','last','dev','initial','chosen','pixels'):
                self.assertEqual(resumed[key],whole[key])
            self.assertNotEqual(whole['best'],whole['initial'])
            self.assertEqual((root/'test/best.g2').read_bytes(),(root/'whole/best.g2').read_bytes())
