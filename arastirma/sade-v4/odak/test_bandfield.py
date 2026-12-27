"""Check input separation, selected frozen weights, arithmetic and the full archive."""
import unittest
from unittest.mock import patch
import numpy as np
import bandfield as a


def table(doc):
    names=("V3","olive","plum","guard.turn","zero","low")
    lines=[]
    def fmt(v):
        return f"{v:.4f}".replace(".",",") if v is not None else "—"
    for title,group in (("Önceki Heldfield","heldfield"),("Yeni hibrit görüntüler","hybrid")):
        part=doc[group]
        lines.extend(["### "+title,"",
            "| Yöntem | Sürekli RMS | FP16 RMS | RGB8 RMS | MAE | Ayrıntı | Ters | Tanımlı | Sessiz | Kosinüs | Tepe |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"])
        rows=part["groups"]["stored"]["all"]
        for n in names:
            r=rows[n]
            values=[fmt(part["groups"][k]["all"][n]["rms"]) for k in a.CODES]
            values.extend([fmt(r["mae"]),fmt(r["detail"]),str(r["reverse"]),str(r["defined"]),
                           str(r["silent"]),fmt(r["cos"]),fmt(r["peak"])])
            lines.append("| "+" | ".join([n,*values])+" |")
        lines.extend(["","| Yöntem | Karşılaştırma | RMS | MAE | Ayrıntı | Ters |",
                      "| --- | --- | ---: | ---: | ---: | ---: |"])
        for n in a.NEW:
            for ref in a.REFS:
                if ref==n:continue
                bad=rows[n]["worse"][ref]
                lines.append("| "+" | ".join([n,ref,*[str(bad[k]) for k in ("rms","mae","detail","reverse")]])+" |")
        lines.extend(["","| Grup | "+" | ".join(names)+" |","| --- |"+" ---: |"*len(names)])
        for tag,summary in part["groups"]["stored"].items():
            if tag!="all":
                lines.append("| "+" | ".join([tag,*[fmt(summary[k]["rms"]) for k in names]])+" |")
        lines.extend(["","| Yöntem | En kötü RMS koşulu | RMS | Tepe koşulu | Satır, sütun, kanal | Kod |",
                     "| --- | --- | ---: | --- | --- | ---: |"])
        for n in names:
            r=rows[n]
            worst,rms=r["worst_rms"]
            pos=", ".join(map(str,r["at"]))
            lines.append(f"| {n} | `{worst}` | {fmt(rms)} | `{r['worst']}` | {pos} | {fmt(r['peak'])} |")
        lines.append("")
    return "\n".join(lines).rstrip()


class Bandfield(unittest.TestCase):
    def test_seeds(self):
        new=list(a.specs())
        old=list(a.h.specs())
        self.assertEqual(len(new),72)
        self.assertEqual(len({r["transform"] for r in new}),24)
        self.assertEqual(len({r["key"] for r in new}),72)
        seeds={r[k] for r in new for k in ("image","transform")}
        self.assertEqual(len(seeds),96)
        self.assertFalse(seeds&{r[k] for r in old for k in ("image","transform")})
        self.assertFalse(seeds&{r[k] for r in a.h.f.f.specs() for k in ("image","transform")})

    def test_independent_steps(self):
        for spec in a.specs():
            frames=a.make(spec)
            self.assertTrue(all(not x.flags.writeable for x in frames))
            f=a.transform(spec["family"],spec["transform"])
            for v,w in zip(frames[:-1],frames[1:],strict=True):
                np.testing.assert_array_equal(f(v),w)
                self.assertTrue(np.isfinite(w).all() and 0.<=w.min()<=w.max()<=1.)
        items=[]
        def step(x):
            items.append(x)
            return x*.5
        with patch.object(a,"transform",return_value=step) as make:
            frames=a.make(next(a.specs()))
        make.assert_called_once()
        self.assertEqual(len(items),3)
        for i,x in enumerate(items):
            self.assertIs(x,frames[i])

    def test_operators(self):
        x=np.arange(5*5*3).reshape(5,5,3)
        corners=a.diagonals(x)
        np.testing.assert_array_equal(corners[0,0],np.broadcast_to(x[1,1],(4,3)))
        np.testing.assert_array_equal(corners[2,2],x[[1,1,3,3],[1,3,1,3]])
        for k,seed in a.FAMILIES.items():
            f=a.transform(k,seed)
            for val in (0.,.3,1.):
                y=f(np.full((64,64,3),val))
                self.assertTrue(0.<=y.min()<=y.max()<=1.)
                if k=="engrave":np.testing.assert_array_equal(y,val)

    def test_frozen_predictions(self):
        w=a.weights()
        x,p,q,_=a.make(next(a.specs()))
        out=a.predict(x,p,q,w)
        for k in a.NEW:
            self.assertEqual(w[k],a.read("orbitband")["trials"][k][-1]["w"])
            m,h=a.b.design(*(v.reshape(-1,3) for v in (x,p,q)))
            raw=a.b.output(m,h,np.array(w[k]))
            np.testing.assert_array_equal(out[k].reshape(-1,3),q.reshape(-1,3)+a.rgb.protect(q.reshape(-1,3),raw))
        grey=np.full((64,64,3),.25)
        for y in a.predict(grey,grey,grey,w).values():
            np.testing.assert_array_equal(y,grey)

    def test_counts(self):
        x=np.full((56,56,3),.5)
        flat=a.h.f.measure(x,x,x)
        rev=a.h.f.measure(x-.25,x+.25,x)
        d={0:{k:flat for k in a.NAMES},1:{k:rev if k=="low" else flat for k in a.NAMES}}
        r=a.aggregate(d)["low"]
        self.assertEqual(r["worse"]["zero"],dict(rms=1,mae=1,detail=0,reverse=1))
        self.assertEqual(r["reverse"],56**2)
        self.assertAlmostEqual(r["rms"],127.5/np.sqrt(2.))

    def test_archive(self):
        doc=a.read("bandfield")
        self.assertTrue(a.verify(doc))
        self.assertIn(table(doc),(a.D/"BANDFIELD.md").read_text())
        first=next(iter(doc["hybrid"]["cases"]["stored"].values()))
        first["low"]["rms"]+=1.
        with self.assertRaises(AssertionError):
            a.verify(doc)


if __name__=="__main__":
    import sys
    if sys.argv[1:]==["--report"]:
        print(table(a.read("bandfield")))
    else:
        unittest.main()
