import struct
import unittest

import numpy as np

from aa_verify import geometry


class Geometry(unittest.TestCase):
    def test_ignore_translation_order_material_and_duplicate(self):
        def sample(points, alpha):
            blob = struct.pack("<23I", 0x4C4F53AF, 9, 1, 2, 1, len(points), *[0]*17)
            blob += bytes(1+16+68) + struct.pack("<I", 512 if alpha else 0)
            blob += bytes(64+8*alpha)
            return geometry(blob + np.asarray(points, "<f4").tobytes())
        points = np.array([[0,0,0],[1,2,3],[1,1,1],[4,2,1]])
        a = sample(points,True)
        self.assertEqual(a,sample(np.vstack((points[::-1],points[1]))+3,False))
        self.assertNotEqual(a,sample(points+[[-1,0,0],[0,0,0],[0,0,0],[0,0,0]],True))
        with self.assertRaises(ValueError):
            geometry(bytes(100))
