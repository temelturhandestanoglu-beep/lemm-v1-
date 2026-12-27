"""Karma taban çözümü, geçişler, kaynaklar ve denetimlerin sınanması."""
import hashlib
import sys,unittest
import numpy as np
import occupancy as o

def verify(doc):
    assert o.verify(doc)
    for k,d in doc['capture']['binaries'].items():
        name='larch/'+k
        if k not in ('renodx_il_sade.spv','renodx_il_sade_ga.spv'):
            assert doc['capture']['generated'][name]==doc['capture']['generated']['observation/'+k]==d
    for group in doc['summary'].values():
        for role in o.ROLES:
            ages=group[role]['ages']
            assert len(ages)==6
            for z in ages:
                assert all(sum(v)==z['n']for v in z['bins'].values())
                assert 0<=z['motion_unmeasured']<=z['motion']<=z['centre_open']<=z['age_open']<=z['state'][0]
                assert z['delta_motion']<=z['delta_open']<=z['delta_usable']<=z['delta_above1']
                assert z['sum_colour']<=sum(z['state'][2:])
    return True


class Occupancy(unittest.TestCase):
    def test_roundtrip(self):
        rng=np.random.default_rng(190201)
        rows={k:rng.integers(0,b,size=2048)for k,b in o.c.BIN.items()}
        word=np.zeros(2048,np.int64)
        for k,n in o.c.BIN.items():
            word=word*n+rows[k]
        channels=(word[:,None]>>np.array([0,8,16]))&255
        rgb=np.rint((channels/255.).astype(np.float16).astype(float)*255.).astype(np.int64)
        data=o.decode(rgb@[1,256,65536])
        for k,v in rows.items():np.testing.assert_array_equal(v,data[k])
        with self.assertRaises(AssertionError):o.decode([0xffffff])

    def test_gate(self):
        def encode(**flags):
            k=0
            for label,n in o.c.BIN.items():
                k=n*k+flags.get(label,0)
            return k
        values=np.array([encode(gap=5),encode(gap=3),encode(),
                         encode(usable=1,trust=2,aux=0,motion=1,colour_delta=3),
                         encode(usable=1,trust=2,aux=1),
                         encode(usable=1,trust=2,aux=0,age=5)])
        row=o.counts(o.sparse(values))
        self.assertEqual(row['state'],[3,1,1,1])
        self.assertEqual((row['age_open'],row['centre_open'],row['motion_unmeasured']),(2,1,1))
        with self.assertRaises(AssertionError):o.counts([[encode(usable=1,trust=2,gap=3),1]])
        with self.assertRaises(AssertionError):o.counts([[encode(motion=1),1]])

    def test_report(self):
        self.assertTrue(verify(o.read('occupancy')))

    def test_observations(self):
        # Kayıttan türetilen, rapordaki gözlemleri sabitleyen denetimler.
        doc=o.read('occupancy')
        lights=doc['summary']['light']['scene']['ages']
        self.assertEqual(lights[0]['state'],[0,72164,81924,1232704])
        self.assertEqual(lights[1]['bins']['aux'][:2],[98,1386694])
        self.assertEqual([q['motion']for q in lights],[0,66,339711,0,0,0])
        for event in ('rise','fall','flash5','flash6'):
            cohort=[o.counts(v['scene']['hist'][2])for k,v in doc['cases'].items()if k.endswith('/'+event)]
            self.assertEqual(len(cohort),6)
            self.assertEqual(sum(v['motion']for v in cohort),339711 if event=='flash5' else 0)
        walk=doc['summary']['uncover']['scene']['ages']
        self.assertEqual([q['state'][0]for q in walk],[0,33988,91726,95508,95508,95508])
        self.assertEqual([q['motion']for q in walk],[0,82,11374,0,0,0])
        for q in walk:self.assertEqual(q['bins']['gap'][0],95508)
        for cohort in doc['summary'].values():
            for q in cohort['scene']['ages']:self.assertEqual(q['motion'],q['motion_unmeasured'])
            for q in cohort['wall']['ages']:
                self.assertEqual((q['state'][0],q['motion'],q['delta_above1']),(q['n'],0,0))

    def test_source(self):
        if SOURCE is None:self.skipTest('Temiz Larch yolu verilmedi')
        source=SOURCE.read_text()
        self.assertEqual(o.sha(SOURCE),o.c.CLEAN)
        record=o.read('occupancy')
        for field,fn in (('capture',o.c.instrument),('fine',o.fine.program)):
            program=fn(source)
            self.assertEqual(hashlib.sha256(program.encode()).hexdigest(),
                             record[field]['generated']['observation/trace.comp'])
            for word in ('imageLoad(','imageStore(','texelFetch(','barrier(','st_meta(','post('):
                self.assertEqual(program.count(word),source.count(word))
            tag='// END_PICTURE'
            self.assertEqual(program[program.index(tag):],source[source.index(tag):])


SOURCE=None
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler kapalı')
    if '--source' in sys.argv:
        i=sys.argv.index('--source')
        SOURCE=o.Path(sys.argv[i+1])
        del sys.argv[i:i+2]
    unittest.main()
