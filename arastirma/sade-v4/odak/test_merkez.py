"""Prevent incomplete, swapped and falsely successful summaries from entering the report."""
import unittest
from unittest.mock import patch

import jointaudit
import jointreport
import tonalaudit
from summary import read,sha,D


class SavedTests(unittest.TestCase):
    def test_different_parents(self):
        keys=read('parity_tonal')['sha256']
        self.assertEqual(keys['shader_parent'],sha(D/'shader.py'))
        self.assertEqual(keys['shader'],sha(D/'tonalshader.py'))
        self.assertNotEqual(keys['shader_parent'],keys['shader'])

    def test_rejection(self):
        bad={n:{} for n in tonalaudit.NEW}
        p=jointaudit.numerical('tonal',bad)
        self.assertEqual(p['vellum']['over'],57)
        self.assertEqual(p['agate']['over'],8)
        self.assertEqual(p['timbre']['over'],0)
        self.assertEqual(bad['vellum']['numeric/all/rounded'],8)

    def test_wrong_count(self):
        def fake(k):
            r=read(k)
            if k=='parity_tonal':
                r['results']['agate']['slots'][0]['over_limit']=0
            return r
        with patch('jointaudit.read',fake),self.assertRaises(AssertionError):
            jointaudit.numerical('tonal',{n:{} for n in tonalaudit.NEW})

    def test_wrong_table(self):
        def fake(k):
            r=read(k)
            if k=='energy_tonal':
                r['test']['all']['methods']['ochre']['N1']=0.
            return r
        with patch('jointreport.read',fake),self.assertRaises(AssertionError):
            jointreport.build()

    def test_full(self):
        text=jointreport.build()
        for word in ('11 seri · 43 aday','181.632','0,0001','120 akış','yeniden hesapladık','725.040'):
            self.assertIn(word,text)
        self.assertIn("let active=candidates.find(r=>r.name==='ochre')",text)
        self.assertEqual(text.count('id="merkez"'),1)
