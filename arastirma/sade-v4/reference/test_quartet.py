import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
from PIL import Image
from quartet import validate,scan

class Test(unittest.TestCase):
    def row(self,i,v):
        a=dict(scene='cut1',frame=i,input_sha256='f'*64,history='take',guides='motion',
               settings='test',family='Small',width=64,height=64,stage='display',network='ngx',
               method='single',png='a.png',png_sha256='1'*64)
        b=dict(a,network='optimized')
        c=dict(b,method='v3-'+str(v))
        d=dict(b,method='v4-'+str(v))
        return [a,b,c,d]
    def test_validate(self):
        for v in [1,2,3]:
            row=self.row(0,v)
            validate(*row)
            for j,bad in [(0,dict(network='standard')),(1,dict(method='real2')),
                          (2,dict(network='standard')),(3,dict(guides='different')),
                          (3,dict(method='v4-'+str(v%3+1))),(3,dict(method='v3-'+str(v)))]:
                with self.assertRaises(ValueError):
                    case=row.copy()
                    case[j]=dict(case[j],**bad)
                    validate(*case)
    def test_sequence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            names=[]
            for i in range(3):
                row=self.row(i,1);paths=[]
                for j,d in enumerate(row):
                    n=f'f{i}_{j}'
                    png=root/(n+'.png')
                    off=[0,1,2,(0,3,2)[i]][j]
                    x=np.full((64,64,3),105+off,np.uint8)
                    x[4:13,8:25,:]+=90
                    Image.fromarray(x).save(png)
                    d.update(png=png.name,png_sha256=hashlib.sha256(png.read_bytes()).hexdigest())
                    paths.append(n+'.json'); (root/paths[-1]).write_text(json.dumps(d))
                names.append(paths)
            path=root/'take.json'
            def test(rows):
                path.write_text(json.dumps(dict(frames=rows,roi=[4,5,24,20])))
                return scan(path)
            r=test(names)
            self.assertEqual((r['worse_than_v3'],r['worse_than_single'],r['temporal_worse']),(1,2,2))
            self.assertEqual(r['changed_channels'],2*64*64*3)
            for rows in [[names[0]],names[::2],names[::-1],[names[1],names[1]]]:
                with self.assertRaises(ValueError):test(rows)
            (root/'f0_1.png').write_bytes(b'not a png')
            with self.assertRaises(ValueError):test(names)
if __name__=='__main__': unittest.main()
