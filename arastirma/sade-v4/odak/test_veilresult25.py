"""Check the one-time blind result against the signed-off SPIR-V and preceding captures."""
import unittest,json
from summary import D,sha,read
import phaseveilscore as score

class Veil(unittest.TestCase):
    def test_pin(self):
        d=read('phaseveil25_score')
        r=read('phaseveil25_capture')
        self.assertEqual(d['sources'],score.sources())
        self.assertEqual(d['frames'],2016)
        self.assertEqual(len(d['records']),12)
        self.assertEqual(sha(D/'evidence/phaseveil25_score.json'),'b4a2f8bbc2b08e92f81fc7adf534f1de0c48e7097ee2ac823e27c545952004a3')
        for k,v in [('manifest','methods'),('record','capture')]:
            self.assertEqual(d[k+'_sha256'],sha(D/('evidence/phaseveil25_'+v+'.json')))
        self.assertEqual(d['manifest_sha256'],'9cb1f46bd0cde5eaf08467551513c92eed7864f1f3eeadba0fdcabb672c6412b')
        self.assertEqual(d['prepared_sha256'],r['prepared_sha256'])
        self.assertEqual(r['files'],d['files'])
        self.assertEqual(r['methods'],read('phaseveil25_methods'))
        for m,tag in zip(r['methods'][-3:],('transportstats','relay25stats','reach25stats'),strict=True):
            g=read(tag)['capture']['generated']
            self.assertEqual(m['source_sha256'],g[m['name']+'/v.comp'])
            for k,h in m['spv_sha256'].items():
                self.assertEqual(g[m['name']+'/'+k],h)
    def test_decision(self):
        d=read('phaseveil25_score')
        total=0
        for k,row in d['records'].items():
            net,material,path=k.split('/')
            self.assertEqual(row['sha'],d['files'][net]['cases'][material+'/'+path])
            for name,m in row['means'].items():
                self.assertEqual(m,score.means(row['scores'][name]['all'],row['n']))
            a,b=row['means']['V3'],row['means']['witness']
            self.assertLess(b['mae'],a['mae'])
            self.assertEqual(b['temporal']>a['temporal'],material=='strand')
            total+=row['regressions']['witness']['new']['scene_colour']
        self.assertEqual(total,6098)
