from unittest import TestCase
import numpy as np
import run as r
from evaluate import relabel

class TestStream(TestCase):
    def test_stream_inputs(self):
        r.configure()
        self.assertEqual(r.o.spec('tekakis','1',True),[['tekakis','1','bare','clean'],['tekakis','1','stripe','event']])
        for power in ('2','3','1.25','switch'):
            with self.assertRaises(ValueError):r.o.spec('tekakis',power)

    def test_shader(self):
        src=r.s.SILL.read_text()
        result=r.s.generate(src)
        self.assertNotIn('V4_ROUTE',result)
        self.assertNotIn('z = post(0u, z, z + trust',result)
        self.assertIn('h += g_stood[1u - pc.slot].rgb;',result)
        self.assertIn('precise vec3 o = post(0u, b.rgb, a.rgb);',result)
        with self.assertRaises(ValueError):r.s.generate(src+' ')

    def test_previous_physical_frame(self):
        src=r.matched.pattern()[0]
        arr=np.zeros((9,3,320,320,4),dtype='f2')
        for j in range(9):
            arr[j,0,:,:,:3]=src[max(0,j-1)]/255
            arr[j,2,:,:,:3]=(j+1)/16
            if j>=2:arr[j,1,:,:,:3]=j/16
        table=r.inspect(arr,'event')
        self.assertTrue(all(z['input_diff_rgb8']==0 for z in table))
        self.assertTrue(all(z['history_vs_previous_answer']['changed']==0 for z in table[2:]))
        self.assertGreater(table[1]['same_frame_response_gap']['changed'],0)
        arr[3,1,0,0,1]+=1
        self.assertEqual(r.inspect(arr,'event')[3]['history_vs_previous_answer']['changed'],1)

    def test_names(self):
        self.assertEqual(relabel({'chime_closer':1,'nested':[{'chime':4}]}),
                         {'tekakis_closer':1,'nested':[{'tekakis':4}]})
