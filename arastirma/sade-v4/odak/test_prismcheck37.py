"""Only fabricated tiny images, no reserved scene import, address lookup or capture."""
from pathlib import Path
import subprocess
import tempfile
import unittest
import numpy as np
import prismcheck37 as p
import phaseveilscore as old

class Scalar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.exe=p.compile_check(cls.tmp.name)
        cls.file=Path(cls.tmp.name)/'tiny'
        cls.fake=np.random.default_rng(8397).integers(0,256,(3,2,2,12,19,38,3),dtype=np.uint8)
        cls.fake[0,1,:,:]=37
        cls.fake.tofile(cls.file)
        cls.names=['V3','ref','test']
        cls.xyz=np.array([[x,y,2 if x<19 else 4] for y in range(4,15) for x in range(11,29)],'<i4')
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def fixture(self,fps,mirror):
        x,y,start=self.xyz.T
        t=start+np.arange(6)[:,None]
        u=t*(60//fps)
        sx=x-(np.minimum(6,u)-np.clip(u-10,0,4))
        if mirror:sx=37-sx
        pairs={m:np.stack([arm[t,y,sx]for arm in self.fake[j,1]]) for j,m in enumerate(self.names)}
        row=old.analyse(self.xyz,pairs)
        row.update(address_sha256=p.digest(self.xyz.tobytes()),screen_sha256=p.digest(sx.astype('<i4').tobytes()))
        raw,log=p.invoke(self.exe,self.file,self.fake.shape,fps,1,mirror,self.xyz)
        return raw,log,self.xyz,self.names,row
    def test_agreement(self):
        for fps in (30,60):
            for mirror in (False,True):
                with self.subTest(fps=fps,mirror=mirror):
                    q=p.compare(*self.fixture(fps,mirror))
                    self.assertLess(q['max_abs'],1e-10)
    def test_wrong_row(self):
        raw,log,xyz,names,row=self.fixture(30,True)
        row['scores']['ref']['all']['movement'][1]+=1
        with self.assertRaisesRegex(ValueError,'movement'):p.compare(raw,log,xyz,names,row)
    def test_changed_mean(self):
        raw,log,xyz,names,row=self.fixture(60,False)
        row['means']['test']['chroma']+=1e-9
        with self.assertRaisesRegex(ValueError,'mean'):p.compare(raw,log,xyz,names,row)
    def test_projection(self):
        raw,log,xyz,names,row=self.fixture(60,True)
        with self.assertRaisesRegex(ValueError,'projection'):p.compare(bytes(3)+raw[3:],log,xyz,names,row)
        with self.assertRaisesRegex(ValueError,'aligned pair'):p.compare(raw[:-1]+bytes([255-raw[-1]]),log,xyz,names,row)
    def test_bad_order(self):
        with self.assertRaises(subprocess.CalledProcessError):
            p.invoke(self.exe,self.file,self.fake.shape,60,0,True,self.xyz[::-1])
if __name__=='__main__':unittest.main()
