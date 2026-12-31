import unittest
from copy import deepcopy

from assess import table


def fake(n):
    names=[str(i) for i in range(n)]
    keys=(*table.KEYS,"ghost2","reverse2","ghost3_6","ghost7p")
    record=dict(n={k:64 for k in keys},values={k:.25 for k in keys})
    panel=dict(rows={k:{"Y":deepcopy(record)} for k in names},
               summary={"Y":{"values":{k:{"mean":.25} for k in keys}}})
    return dict(model="test",regression_only=True,
                files={name:names for name in ("ray2","light32")},
                sets={k+"_"+mode:deepcopy(panel) for k in ("ray2","light32") for mode in ("fp32","srgb8")})


class TableTest(unittest.TestCase):
    def test_safety(self):
        d=fake(9)
        table.check(d,"test")
        table.check(fake(8),"test")
        with self.assertRaises(ValueError):
            table.check(fake(7),"test")
        with self.assertRaises(ValueError):
            table.check(d,"other")
        d["sets"]["light32_srgb8"]["rows"]["1"]["Y"]["values"]["ghost7p"]=.6
        with self.assertRaises(ValueError):
            table.check(d,"test")

    def test_unpaired(self):
        d=fake(9)
        del d["sets"]["ray2_srgb8"]["rows"]["0"]
        with self.assertRaises(ValueError):
            table.check(d,"test")
