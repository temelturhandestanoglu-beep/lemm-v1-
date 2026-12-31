import unittest
from stress2 import sweep


class Isolated(unittest.TestCase):
    def test_identity(self):
        result = sweep(lambda x: x)
        self.assertEqual(len(result), 13)
        for row in result.values():
            self.assertGreaterEqual(row["active_n"], 64)
            self.assertEqual(row["active_mae"], 0.)
            self.assertEqual(row["return_mae"], 0.)
            self.assertEqual(row["excess_delta"], 0.)

    def test_color_response(self):
        result = sweep(lambda x: (x+.08).clip(0,1))
        self.assertGreater(result["window"]["extra_clip"], 0.)
        self.assertGreater(result["crosshair"]["active_mae"], 0.)
        self.assertEqual(result["crosshair"]["ui_external_mae"], 0.)
        self.assertEqual(result["crosshair"]["ui_auto_mae"], 0.)
        self.assertGreater(result["menu"]["ui_auto_mae"], 0.)
        self.assertIsNone(result["weapon"]["ui_external_mae"])
