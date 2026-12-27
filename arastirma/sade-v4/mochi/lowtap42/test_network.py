import unittest
from unittest.mock import patch
import network as x

class LowBinding(unittest.TestCase):
    def test_identity(self):
        mods=x.modules()
        self.assertEqual(set(mods),set(x.pt.b.NAMES))
        self.assertFalse(any(mods[k]==x.pt.b.EXPECTED[k] for k in mods))

    def test_selection(self):
        # Stock open counts exercise the selector only. They cannot prove an experimental execution.
        for m in ('small','silver'):
            opened=x.g.load(x.LAB/'batch'/('recipient42_'+m+'a')/'opened.json')
            with patch.object(x.pt,'bindings',return_value=x.modules()):
                sel=x.pt.selection(opened,{},m)
                self.assertEqual(sel['model'],m)
                self.assertEqual(sel['post_sha256'],x.modules()[x.pt.POST])
                with self.assertRaises(ValueError):x.pt.selection(opened,{'NR_HPASS':'1'},m)
                with self.assertRaises(ValueError):x.pt.selection(opened,{},'silver' if m=='small' else 'small')

    def test_only_experimental_methods(self):
        self.assertEqual({(a,z) for a,z,_,_ in x.p.jobs()},{('spar','3'),('aralik','2'),('chime','1')})
        for m,t in [('small','test'),('x','a'),('silver','')]:
            with self.assertRaises(ValueError):x.setup(m,t,False)
