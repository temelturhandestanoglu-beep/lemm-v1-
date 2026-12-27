"""Verify secondary test inputs separately from all repair methods."""
import shutil
import subprocess
import tempfile
from pathlib import Path
import unittest
import numpy as np
import analyze as a
import second


class MaterialInputs(unittest.TestCase):
    def test_materials(self):
        x,y=np.meshgrid(np.arange(320),np.arange(320))
        plane=second.wall(x,y)
        self.assertTrue((plane[:112]==[29,32,37]).all())
        self.assertTrue((plane[112:208, :, 0]>=83).all())
        self.assertEqual(set(np.unique(plane[208:,:,0])),{125,153})
        self.assertTrue((np.abs(plane-second.STRIPE).max(-1)>32).all())

    @unittest.skipUnless(shutil.which('g++'),'g++ unavailable')
    def test_colour_program_matches_scorer(self):
        raw=second.source(a.scoring.HOST.read_text())
        paint=raw[raw.index('p[0]=stripe?'):raw.index('p[3]=255;')]
        sample="""
#include <cstdio>
int main() {
 for (unsigned active=0;active<2;active++)
  for (unsigned t=0;t<8;t++)
   for (unsigned y=0;y<320;y++) for (unsigned x=0;x<320;x++){
    const bool stripe=active && x>=32+8*t && x<56+8*t && y>20 && y<300;
    unsigned char p[3];
"""+paint+"""
    std::fwrite(p,1,3,stdout);
   }
}
"""
        with tempfile.TemporaryDirectory() as d:
            exe=Path(d)/'paint'
            subprocess.run(['g++','-x','c++','-std=c++17','-o',str(exe),'-'],
                           input=sample.encode(),check=True)
            compiled=subprocess.check_output([str(exe)])
        saved=a.scoring.wall,a.scoring.STRIPE
        try:
            a.scoring.wall,a.scoring.STRIPE=second.wall,second.STRIPE
            inputs=[a.sequence(state) for state in [False,True]]
            reference=b''.join(x[0].tobytes() for x in inputs)
            self.assertTrue(reference==compiled)
            self.assertEqual(len(reference),4915200)
            for planes in inputs:
                raw,flow,z=planes
                self.assertEqual(raw.shape,(8,320,320,3))
                np.testing.assert_array_equal((flow[1:,:,:,0]<0),z[1:]<.5)
                self.assertFalse(np.any(flow[0]))
        finally:
            a.scoring.wall,a.scoring.STRIPE=saved


if __name__=='__main__':
    unittest.main()
