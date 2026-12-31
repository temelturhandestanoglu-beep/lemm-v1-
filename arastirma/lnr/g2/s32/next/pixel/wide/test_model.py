import unittest,torch,numpy as np,json
from wide import model,learn,p20_engine
from pnet import load
class Model(unittest.TestCase):
    def test_wire(self):
        data=(model.ROOT/'p20.lnp').read_bytes()
        self.assertEqual(data,model.target())
        for bad in [data[:-1],data+b'x',data[:16]+b'0000'+data[20:],data[:-1]+bytes([data[-1]^1])]:
            with self.assertRaises(ValueError):model.unpack(bad)
        self.assertEqual(model.sources(data),p20_engine.sources())
    def test_inference(self):
        torch.set_num_threads(1)
        x=np.random.default_rng(2027).random((31,75,3),dtype='f')
        data=model.target()
        ref=learn.predict(load(learn.P17),x[None],p20_engine.weights())[0]
        np.testing.assert_array_equal(ref,model.infer(data,x))
    def test_solve(self):
        gate=json.loads((model.ROOT/'gate.json').read_bytes())
        g=np.mean(list(gate['moments'].values()),axis=0)
        z=np.linalg.solve(g[:5,:5]+1.e-6*np.eye(5),g[:5,5])
        np.testing.assert_allclose(z,gate['weights'],rtol=1e-6,atol=1e-7)
