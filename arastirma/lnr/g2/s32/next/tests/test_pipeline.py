import unittest,tempfile,zipfile,json
from unittest.mock import patch
from pathlib import Path
import numpy as np
import torch
from vault import HERE,read,sha
import intervention as it,pipeline as p
from tiled import tiled
import radiance

class Jobs(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.home=Path(self.t.name)
        a=torch.rand((2,256,37),generator=torch.Generator().manual_seed(391))
        a[1,:128,27:30]=a[0,:128,27:30]
        self.data=[a.clone() for _ in range(3)]

    def test_next_and_corruption(self):
        stats={name:{'cue':{'summary':{'all':{'gain':1}}},
              'decoy':{'summary':{'all':{'false_response':0}}}} for name in ('fp32','srgb8')}
        jobs=[('r29',947),('r30',947)]
        with patch.object(it,'prepare',return_value=self.data),patch.object(it,'assess',return_value=stats) as mock:
            def go(stop=None):return p.advance(self.home,jobs,steps=5,stop=stop)
            self.assertEqual(go(2)['status'],'paused')
            self.assertEqual(go()['job'],'r29-947')
            self.assertEqual(go()['job'],'r30-947')
            self.assertEqual(go()['status'],'queue exhausted')
            self.assertEqual(mock.call_count,2)
            (self.home/'r29-947/model.lnr').write_bytes(b'bad')
            with self.assertRaises(ValueError):go()

    def test_adam_and_order(self):
        with patch.object(it,'prepare',return_value=self.data):
            self.assertTrue(p.continuity(self.home)['identical'])

    def test_wrong_data_and_damaged_checkpoint(self):
        it.fit(self.data,self.home,'r30',steps=5,stop=2)
        self.data[0][0,0,2]+=1
        with self.assertRaises(ValueError):it.fit(self.data,self.home,'r30',steps=5)
        key=json.loads((self.home/'resume.json').read_bytes())['digest']
        (self.home/(key+'.pt')).write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError,'digest'):it.fit(self.data,self.home,'r30',steps=5)

    def test_tiled(self):
        m=radiance.load(HERE/'models/r32.lnr')
        x=np.random.default_rng(391).random((2,67,77,3),dtype='f')
        self.assertLessEqual(abs(radiance.pre(m,x)[1]-tiled(m,x,step=32)).max(),5e-5)
        with self.assertRaises(ValueError):tiled(m,x,pad=29)

    def test_windows_source(self):
        from hashlib import sha256
        w=read('evidence/r32-windows.json')
        path=HERE/'delivery/r32-win-source.zip'
        self.assertEqual(sha(path),w['archive'])
        with zipfile.ZipFile(path) as z:
            self.assertEqual(len(z.namelist()),len(set(z.namelist())))
            self.assertEqual(z.read('selected.lnr'),(HERE/'models/r32.lnr').read_bytes())
            self.assertEqual(sha256(z.read('package.json')).hexdigest(),w['package'])
            manifest=json.loads(z.read('package.json'))
            self.assertEqual(set(z.namelist()),set(manifest['files'])|{'package.json','LNR.ps1'})
            for k,d in manifest['files'].items():
                self.assertEqual(sha256(z.read(k)).hexdigest(),d)
            for k in z.namelist():
                self.assertIn(Path(k).suffix,{'.py','.ps1','.cpp','.h','.c','.json','.md','.lnr'})
                self.assertFalse('..' in Path(k).parts or k.startswith('/'))
                if not k.endswith('.lnr'):z.read(k).decode('utf8')
