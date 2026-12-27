"""Independent structural and negative tests. No Vulkan instance or real model."""
import re
import subprocess
import unittest

import cost as c


class StaticTests(unittest.TestCase):
    def test_bad_size_and_instruction(self):
        for raw in (b"",bytes(20),bytes(25)):
            with self.assertRaises(ValueError):
                c.words(raw)
        for first in (0,6<<16|54):
            with self.assertRaises(ValueError):
                list(c.walk([0]*5+[first,1]))

    def test_words_and_shared_pointer(self):
        w = c.array("I",[0x07230203,0x10600,0,16,0])
        for op,args in [(32,[2,4,1]),(59,[2,3,4]),(65,[2,4,3,8]),(61,[1,5,4]),
                        (62,[3,5]),(62,[9,5]),(61,[1,6,9]),(148,[1,7,5,6]),(136,[1,8,5,6]),
                        (224,[10,11,12]),(250,[5,6,7])]:
            w.extend([((1+len(args))<<16)|op,*args])
        m = c.cost(w.tobytes())
        self.assertEqual([m[k] for k in ("shared_load","shared_store","float_sites","OpDot","OpFDiv",
                                          "OpControlBarrier","OpBranchConditional")],[1,1,2,1,1,1,1])
        with self.assertRaises(ValueError):
            c.difference(m,{})

    def test_schedule_and_push_words(self):
        self.assertEqual(c.schedule(True),[(0,0),(1,0),(0,1),(1,1)])
        self.assertEqual(c.schedule(False,1),[(0,1),(6,1),(4,1),(2,1),(1,1)])
        self.assertEqual(c.push_values(3,0,True),{4:1,5:0,6:2,7:0x10000000,13:0x3f800000})
        self.assertEqual(c.push_values(1,1,False),{4:1,5:1,6:2,7:0x10013040,13:0xbf800000})
        for p,s in ((2.5,1),(2,2),(4,0)):
            with self.assertRaises(ValueError):
                c.push_values(p,s,False)


class FrozenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (c.b.DEFAULT/"build/renodx/v3").exists():
            raise unittest.SkipTest("Private SPIR-V required")
        cls.path = c.b.DEFAULT/"build/renodx/v3"/c.b.PAIR[0]
        cls.raw = cls.path.read_bytes()

    def test_independent_disassembly(self):
        text = subprocess.check_output(["spirv-dis","--raw-id",self.path],text=True)
        census = c.cost(self.raw)
        for name in c.CODES.values():
            self.assertEqual(census["Op"+name],len(re.findall(r"\bOp"+name+r"\b",text)),name)

    def test_in_memory_only(self):
        d = c.specialize(self.raw,c.push_values(3,1,True))
        self.assertNotEqual(self.raw,d)
        self.assertEqual(self.raw,self.path.read_bytes())
        self.assertEqual(c.HASH(self.raw),c.b.PAIRS["v3"][1])
        subprocess.run(["spirv-val","--target-env","vulkan1.3","-"],input=d,check=True)
        text = subprocess.check_output(["spirv-dis","--raw-id","-"],input=d).decode()
        self.assertRegex(text,r'OpConstant %\d+ 268435456\b')
        w = c.words(self.raw)
        loc = next(i for i,op,a in c.walk(w) if op==72 and list(a[1:])==[7,35,44])
        w[loc+4] += 4
        with self.assertRaisesRegex(ValueError,"offset"):
            c.specialize(w.tobytes(),c.push_values(3,0,True))

    def test_record_if_present(self):
        path = c.D/"cost.json"
        if not path.exists():
            self.skipTest("result not produced yet")
        data = c.read(path)
        inv = c.inventory(c.b.DEFAULT)
        rows = data["methods"]
        self.assertEqual(set(inv),set(rows))
        for name,row in rows.items():
            self.assertEqual(set(row["pipelines"]),{"0","1","2","2wide","4","6"})
            self.assertEqual(inv[name][1],row["sha256"])
            self.assertEqual(set(row["display"]),set(map(str,inv[name][2])))
            for p,values in row["display"].items():
                self.assertEqual(set(values),{"ordinary0","ordinary1","reset0","reset1"})
                for k,stats in values.items():
                    self.assertEqual(stats["OpFunctionCall"],0)
                    if name != "v3":
                        old = rows["v3"]["display"][p][k]
                        delta = row["display_delta"][p][k]
                        self.assertEqual(stats,{i:old[i]+delta.get(i,0) for i in old})


if __name__=="__main__":
    unittest.main()
