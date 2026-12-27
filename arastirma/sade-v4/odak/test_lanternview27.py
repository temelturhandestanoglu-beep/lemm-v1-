"""Arşivin içinden de çalışabilen bağımsız testler."""
import json
import unittest
import lanternview27 as v


class Mechanics(unittest.TestCase):
    def test_prior(self):
        plan,old = (json.loads((v.D/v.key(k)).read_bytes()) for k in v.DOCS[:2])
        self.assertEqual([[round(a,2),round(b,2)] for a,b in v.development(plan,old)],
                         [[-96.59,-61.17],[-52.68,-14.02],[-78.46,-23.00]])
        old["results"][v.F]["fringe"]["new"]["scene_colour"] += 1
        with self.assertRaises(ValueError):
            v.development(plan,old)

    def test_jumps(self):
        counts = {"new":[1]*5,"stable":[6]*5}
        row = {"n":6,"small_steps":{"m":{"step_any":[2]*5,"colour_any":[3]*5}},
               "jumps":{"m":{"scene":{"step":counts,"colour":counts}}},
               "regressions":{"m":{"new":{"scene_step":5,"scene_colour":5,"halo":2}}}}
        self.assertEqual(v.steps(row,"m"),[5,5,10,5,2])
        counts["new"][1] = 4
        with self.assertRaises(ValueError):
            v.steps(row,"m")

    def test_frame(self):
        scores = {k:10 for k in v.NAMES}
        scores[v.F] = 30
        hit = dict(scores=scores,frame=2,count=5,delta=20,mean=4)
        v.validate_hit(hit,"worst","frame","V3")
        with self.assertRaises(ValueError):
            v.validate_hit(hit,"worst","frame",None)
        hit["count"] = 2
        with self.assertRaises(ValueError):
            v.validate_hit(hit,"worst","frame","V3")

    def test_address(self):
        def case(delta,n):
            hit = dict(scores={"V3":1,"echo":2,v.F:1+delta},frame=5,count=n,delta=delta,mean=delta/n,
                       x=9,y=20,age=3)
            return {"contrasts":{"V3/"+v.F:{k:{size:hit for size in v.SIZE} for k in v.PEAKS}}}
        data = {"base/flare/fps30":case(200,100),"alt/shadow/fps60":case(60,10)}
        rows = list(v.local(data,"V3"))
        self.assertIn("A · Parlama",rows[0][1])
        self.assertIn("B · Gölge",rows[2][1])
        self.assertEqual(rows[2][-1],"6,000")

    def test_format(self):
        self.assertEqual(v.num(-1234.56,2),"−1.234,56")
        self.assertIn("−50,00",v.change(1,2))
        self.assertEqual(v.change(1,0),"—")

    def test_zip(self):
        raw = {"test":b"abc"}
        data = v.archive(raw)
        v.audit(data,raw)
        with self.assertRaises(ValueError):
            v.audit(data,{"test":b"abd"})


class Recorded(unittest.TestCase):
    def test_summary(self):
        files = v.payload()
        html = files[v.TITLE+".html"].decode()
        self.assertNotIn("<script",html)
        self.assertNotIn("https:",html)
        self.assertIn("10.500",html)
        score,ranges = v.validate(files)
        self.assertEqual(v.counts(score["records"],v.F),["18.425","1.114","19.709","2.060","961"])
        self.assertEqual(v.counts(score["records"],"echo")[-2:],["2.303","832"])
        self.assertEqual([round(max(100*(r["means"][v.F][k]/r["means"]["V3"][k]-1) for r in score["records"].values()),2)
                          for k in v.SIGNS],[-51.28,-16.79,-14.66])
        self.assertTrue(all(r["means"][m][k]<r["means"]["V3"][k]
                            for k in v.SIGNS for r in score["records"].values() for m in v.NAMES[1:]))
        for tag in (n+"/"+k for n in v.NETS for k in v.CASES):
            self.assertIn(v.label(tag),html)
        self.assertTrue(all(not k.endswith((".bin",".spv")) for k in files))
        v.audit(v.archive(files),files)
        for line in files["SHA256SUMS"].decode().splitlines():
            pin,k = line.split("  ")
            self.assertEqual(pin,v.sha(files[k]))

    def test_inconsistent(self):
        files = v.payload()
        for k in ("lantern27_method","lantern27_input","lantern27_capture","rb26d_matrix"):
            name = v.key(k)
            with self.subTest(k=k), self.assertRaises(ValueError):
                v.validate({**files,name:files[name]+b" "})
        k = v.key("lantern27_score")
        score = json.loads(files[k])
        score["records"]["base/flare/fps30"]["means"][v.F]["mae"] += 0.1
        with self.assertRaises(ValueError):
            v.validate({**files,k:json.dumps(score).encode()})


if __name__=="__main__":
    unittest.main()
