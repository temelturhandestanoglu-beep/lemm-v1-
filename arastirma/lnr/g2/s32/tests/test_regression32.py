import json
from pathlib import Path
import tempfile
import unittest
import numpy as np

import regression32 as reg


class Regression32(unittest.TestCase):
    def test_reject_different_generator(self):
        root=Path(".work")
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as temp:
            p=Path(temp)
            (p/"manifest.json").write_text(json.dumps({"split":"exam","scenes":[]}))
            with self.assertRaises(ValueError):
                reg.legacy(p)

    def test_paired_sign_and_undercoverage(self):
        x={f"scene-{i}":.4 for i in range(8)}
        y={k:.5 for k in x}
        r=reg.compare(x,y)
        self.assertTrue(r["improved"])
        self.assertFalse(reg.compare(y,x)["safe"])
        x["scene-7"]=None
        self.assertIsNone(reg.compare(x,y)["ci"])
        self.assertEqual(reg.compare(x,y)["families"],7)

    def test_material_contributions_and_empty_mask(self):
        error=np.arange(1200).reshape(20,60)/1200
        visible=np.ones_like(error,bool)
        masks={"left":error<.5,"right":error>=.5,"empty":~visible}
        r=reg.strata(error,visible,masks)
        self.assertAlmostEqual(sum(r[k]["contribution"] for k in ("left","right")),error.mean())
        self.assertIsNone(r["empty"]["mean"])
        self.assertEqual(r["empty"]["n"],0)

    def test_negative_control_has_no_new_crop_access(self):
        with self.assertRaises(ValueError):
            reg.crop_input({"split":"exam"},1920,"face")
