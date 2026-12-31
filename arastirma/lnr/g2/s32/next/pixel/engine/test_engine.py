"""Independent compact arithmetic checks, model identity, trace and source chains."""
import hashlib,json,math,struct,subprocess as sp,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from . import native_pixel as n,parity_pixel as parity,runner as e
HERE=Path(__file__).resolve().parent

def fixed(v=21,w=12):
    # Manual OI, bias, OI, bias, OI, bias, cast terms. No PyTorch model construction.
    a=[0.0]*(24*w+w+w*w+w+12*w)
    a.extend([.02,.01,.03,.06,-.02,.04,.25,-.75,.9,.006,-.3,.08,0.,0.])
    return a

def packed(a,v=21,w=12):
    data=struct.pack('<%df'%len(a),*a)
    tag=2166136261
    for b in data:tag=((tag^b)*16777619)&0xffffffff
    return struct.pack('<4s11I',b'LNG3',v,w,len(a),tag,1,709,1,0,32,3,3)+data

class Tiny(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        e.WORK.mkdir(parents=True,exist_ok=True)
        cls.temp=tempfile.TemporaryDirectory(dir=e.WORK)
        cls.folder=f=Path(cls.temp.name)
        (f/'model.h').write_text(n.header({'version':21,'width':12,'params':len(fixed())}))
        (f/'cpu.cpp').write_text(n.cpu(SimpleNamespace(version=21)))
        sp.run(['g++','-O1','-ffp-contract=off','-std=c++17','cpu.cpp','-o','cpu'],cwd=f,check=True)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def evaluate(self,data,x=(.4,.8,.95),mode='center'):
        f=self.folder
        (f/'m.lnr').write_bytes(data)
        return sp.run([f/'cpu','m.lnr','1','1',mode],cwd=f,capture_output=True,input=struct.pack('<3f',*x))
    def test_hand(self):
        # Local weights = [0.75,0,1], free term clipped at -0.1.
        l=.02+.75*(.06-.02)+.006
        cr=.01-.1
        cb=.04+.08
        expected=(.4+l+cr,.8+l-(.2126*cr+.0722*cb)/.7152,1.)
        out=self.evaluate(packed(fixed()))
        self.assertEqual(out.returncode,0)
        for x,y in zip(struct.unpack('<3f',out.stdout),expected):
            self.assertAlmostEqual(x,y,6)
    def test_constant_no_support(self):
        y=self.evaluate(packed(fixed()),(.25,.25,.25),'normal')
        self.assertEqual(y.stdout,struct.pack('<3f',.25,.25,.25))
    def test_malformed(self):
        a=fixed()
        for raw in (b'',packed(a)[:-1],packed(a)+b'a',packed(a,w=32),packed(a,v=20),
                packed(a+[0.]),packed(a[:-1]+[float('nan')]),packed(a[:-1]+[float('inf')]),
                packed(a[:-1]+[8.1])):
            self.assertNotEqual(self.evaluate(raw).returncode,0)
        for x in (-1.,1.001,float('nan')):
            self.assertNotEqual(self.evaluate(packed(a),(0,x,0)).returncode,0)
        self.assertNotEqual(self.evaluate(packed(a),mode='ghost').returncode,0)

class Evidence(unittest.TestCase):
    def test_controls(self):
        self.assertTrue(parity.passed(dict(peak=5e-5,p99=1e-5)))
        self.assertFalse(parity.passed(dict(peak=5.01e-5,p99=1e-5)))
        self.assertFalse(parity.passed(dict(peak=5e-5,p99=1.01e-5)))
    def test_binding(self):
        for path in HERE.glob('p*-parity.json'):
            label=path.stem.split('-')[0]
            r=json.loads(path.read_bytes())
            live=HERE/(label+'-live.json')
            if not live.exists():continue
            game=json.loads(live.read_bytes())
            self.assertEqual(game['spec'],r['spec'])
            self.assertTrue(r['passed'] and r['alpha'] and r['zero'] and r['rgb8_peak']<=1)
            self.assertEqual(r['tiled']['peak'],0)
            self.assertEqual(r['probe'],e.sha(HERE/'gl_probe.cpp'))
            self.assertEqual({u['ordinal']for u in game['samples']},{1,2,3,7,24,41,53,60,160,168})
            self.assertTrue(game['passed'])
            self.assertEqual(game['summary']['counts']['missed'],0)
            self.assertEqual(game['package'],e.digest(e.encode([game['spec'],game['files']])))
