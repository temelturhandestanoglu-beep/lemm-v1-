from pathlib import Path
import unittest
import numpy as np,torch,subprocess as sp,os
import spatial,fast
from game.proof import codes,floats

ROOT=Path(__file__).resolve().parents[1]
class Chain(unittest.TestCase):
    def test_color(self):
        x=np.arange(256,dtype='u1')
        np.testing.assert_array_equal(codes(floats(x)),x)
        self.assertAlmostEqual(float(floats(np.array([128]))[0]),.2158605,places=6)
    def test_independent(self):
        exe=Path(os.environ.get('G2_CPU',ROOT/'.work/build/g2cpu'))
        if not exe.is_file():self.skipTest('build g2cpu first')
        rng=np.random.default_rng(99)
        x=rng.random((5,17,29,3),dtype='f')
        for name in ['pilot','s8','s16','s32','fast']:
            path=ROOT/'models'/(name+'.g2')
            cmd=[exe,path,'29','17']
            m=(fast if name=='fast' else spatial).decode(path.read_bytes())
            with torch.no_grad():
                z=spatial.tensor(x)
                features=(*m.layers(z),m(z).clamp(0,1))
                expected=np.concatenate([v.permute(0,3,4,1,2).reshape(5,-1).numpy() if v.ndim==5
                    else v.permute(0,2,3,1).reshape(5,-1).numpy() for v in features],axis=1)
            actual=np.frombuffer(sp.check_output(cmd+['layers'],input=x.tobytes()),'<f4').reshape(5,-1)
            delta=np.abs(expected-actual)
            self.assertLessEqual(np.percentile(delta,99),1e-5)
            self.assertLessEqual(delta.max(),5e-5)
            sent=x.copy();sent[0,0,0,0]=np.nan
            for bad in (sent.tobytes(),b'',x.tobytes()[:-1]):
                self.assertNotEqual(sp.run(cmd,input=bad,capture_output=True).returncode,0)
        self.assertNotEqual(sp.run([exe,ROOT.parent/'model/A1.lnm','29','17'],input=x.tobytes(),capture_output=True).returncode,0)
