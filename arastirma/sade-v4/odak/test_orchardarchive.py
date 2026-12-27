import unittest
from unittest.mock import patch
import lavastudy as s
from summary import D,read
class Historical(unittest.TestCase):
    def test_active(self):
        for k in ('series.py','lavastudy.py'):
            with patch.object(s,'sha',side_effect=lambda p,digest=s.sha:'0'*64 if p==D/k else digest(p)):
                with self.assertRaises(AssertionError):s.verify(read('lavastudy'))

    def test_archive(self):
        for k in ('series.py','lavastudy.py'):
            with patch.object(s,'sha',side_effect=lambda p,digest=s.sha:'f'*64 if p==D/'history22'/k else digest(p)):
                with self.assertRaises(AssertionError):s.verify(read('lavastudy'))

    def test_replay(self):
        import series,runpy
        original=runpy.run_path(str(D/'history22/series.py'))
        legacy=original['script']
        legacy.__globals__['D']=D
        for phase in original['groups']:
            self.assertEqual(series.script(phase),legacy(phase))
        self.assertEqual(len(original['groups']),22)
        self.assertEqual(series.groups['orchard'],('orchardshader','olive cherry plum quince'))
