"""Ret kaydı başarısız olmalı. Kontrolleri atlayan veya kapsamı değiştiren kayıt kabul edilmez."""
import json
import unittest
import numpy as np
import reject29 as r


class TestReject29(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads(r.OUT.read_text())

    def test_original_failure(self):
        d = self.d
        self.assertEqual(d["status"], "rejected")
        self.assertIs(d["verified"], False)
        self.assertEqual(r.first_failure(d), d["error"])
        self.assertEqual(d["error"]["candidate"], "twill")
        self.assertEqual(d["error"]["case"], "base/dark/rise")
        self.assertEqual(d["error"]["values"], dict(outside=2084, control=0, control_total=0))
        self.assertEqual(d["identities"]["script"], r.sha(r.D/"reject29.py"))
        self.assertEqual(d["identities"]["record_sha256"], r.CAPTURES)
        self.assertEqual(d["capture"]["sources"], r.plait29.sources())
        self.assertEqual(len(d["records"]), 8)

    def test_original_predicates(self):
        for name, controls in (("plum", ("outside", "control", "control_total")),
                               ("variance", ("outside", "bare"))):
            full = dict.fromkeys(controls, 0)
            self.assertTrue(r.clause(name, full))
            for key in controls:
                self.assertFalse(r.clause(name, dict(full, **{key: 1})))

    def test_records(self):
        for key, row in self.d["records"].items():
            for name in r.NAMES:
                audit = self.d["rejection"]["cases"][key][name]
                c = row["changes"][name]
                d = self.d["differences"][key][name]
                self.assertEqual(c["outside"], audit["plum"]["channels"])
                self.assertEqual(d["outside"], audit["variance"]["outside"])
                self.assertEqual(audit["plum"]["clause_pass"], r.clause("plum", c))
                self.assertEqual(audit["variance"]["clause_pass"], r.clause("variance", d))
                for measure in audit.values():
                    n = measure["outside"]
                    self.assertEqual(n, sum(measure["ages"]))
                    self.assertEqual(measure["ages"], list(map(sum, measure["slots"])))
                    self.assertEqual(n, sum(measure["states"].values()))
                    self.assertEqual(n, measure["valid_gap0"] + measure["invalid_positive"])
                    self.assertEqual(n, measure["new_positive"])
                    self.assertEqual(measure["clean"]+measure["clean_channels"]+measure["clean_total"], 0)
                    self.assertEqual(n > 0, measure["peak"] is not None)

    def test_group_rejection(self):
        for name, v in self.d["rejection"]["candidates"].items():
            self.assertEqual(v["decision"], "rejected")
            for label in r.CHECKS:
                self.assertEqual(v[label], r.combine([p[name][label] for p in self.d["rejection"]["cases"].values()]))
            t = name == "twill"
            self.assertEqual(v["plum"]["clause_pass"], not t)
            self.assertFalse(v["variance"]["clause_pass"])
            self.assertEqual(v["plum"]["outside"], 1602 if t else 0)
            self.assertEqual(v["plum"]["channels"], 4124 if t else 0)
            self.assertEqual(v["variance"]["valid_gap0"], 1925)
            self.assertEqual(v["variance"]["outside"], 3527 if t else 1925)
            self.assertEqual(v["variance"]["positive_byte0"], 66 if t else 0)
            self.assertEqual(v["variance"]["positive_byte255"], 0)

    def test_signed_steps(self):
        pair = np.zeros((2, 6, 1, 3), np.uint8)
        control = pair.copy()
        # 255 → -1 değişimi uint8 aritmetiğinde görünmezdi.
        pair[0, 0, 0, :2] = 255
        control[0, 1, 0, :2] = 1
        flags = np.zeros((2, 6, 1, 6), bool)
        flags[..., 0] = True
        flags[..., 2] = True
        flags[:, 0, :, 2] = False
        support = np.zeros((6, 1), bool)
        support[2] = True
        info = r.breakdown(pair, control, support, flags, {"O": ~support, "Z": support},
                           np.zeros((6, 1), np.uint8), np.array([[1, 3, 5]]))
        self.assertEqual(info["outside"], 2)
        self.assertEqual(info["channels"], 4)
        self.assertEqual(info["positive_byte0"], 1)
        self.assertEqual(info["step_both_outside"], [1, 0, 0, 0, 0])
        self.assertEqual(info["step_crossing"], [0, 1, 0, 0, 0])
        self.assertEqual(info["peak"]["frame"], 5)


if __name__ == "__main__":
    unittest.main()
