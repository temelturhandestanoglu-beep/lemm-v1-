"""Only synthetic v28 metadata and fixed WARP recipe numbers are used here."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
import scene


class Plan(unittest.TestCase):
    def test_stable(self):
        ids = scene.order()
        self.assertEqual(sorted(ids), list(range(12)))
        self.assertEqual(ids, list(scene.HISTORY))
        for k, n in [('same',6),('mixed',3),('changed',0)]:
            self.assertEqual(len(set(ids[:6]) & set(scene.ROUTES[k])), n)

    def test_mismatch(self):
        for bad in ('version', 'guid', 'platform', 'signature', 'root', 'catalog', 'index'):
            self.assertEqual(scene.order(bad), [])
        self.assertEqual(scene.order('onebody'), [i for i in scene.HISTORY if i!=0])
        self.assertEqual(scene.order('unknown'), [])

    def test_demand_does_not_change_order(self):
        before = scene.order()
        routes = scene.ROUTES
        try:
            scene.ROUTES = {}
            self.assertEqual(scene.order(), before)
        finally:
            scene.ROUTES = routes

    def test_coverage(self):
        self.assertEqual(scene.arguments('changed','direct',0), ['direct','0','-',scene.code(scene.ROUTES['changed'])])
        self.assertEqual(scene.arguments('mixed','early',1024)[2],scene.code(scene.HISTORY[:6]))
        self.assertEqual(scene.arguments('same','all1',1024)[2],scene.code(scene.HISTORY))


if __name__ == '__main__':
    unittest.main()
