"""Kaydı ve uç koşullarda eski denetimlerin korunduğunu doğrula."""
import unittest
import gapprobe as g
import numpy as np

COUNTS=("new","new_rgb_stable","raw_over","rounding_required")
METRICS=(*COUNTS,"raw_peak","rounded_peak","worst")


def check_parts(parts,count):
    assert set(parts)=={"all","dark","rest"}
    total=parts["all"]
    assert total["n"]==count
    for key in ("n","stable","rgb_stable",*COUNTS):
        np.testing.assert_array_equal(total[key],np.add(parts["dark"][key],parts["rest"][key]))
    for key in ("raw_peak","rounded_peak"):
        np.testing.assert_array_equal(total[key],np.maximum(parts["dark"][key],parts["rest"][key]))
    for row in parts.values():
        assert 0<=row["rgb_stable"]<=row["stable"]<=row["n"]
        for key in METRICS:
            a=row[key]
            assert len(a)==len(g.NAMES) and a[2:4]==a[4:]
        for j in range(len(g.NAMES)):
            assert 0<=row["new_rgb_stable"][j]<=min(row["new"][j],row["rgb_stable"])
            assert 0<=row["rounding_required"][j]<=row["new"][j]<=row["stable"]
            assert 0<=row["raw_over"][j]<=row["stable"]
            assert (row["new"][j]>0)==(row["rounded_peak"][j]>1)
            assert (row["raw_over"][j]>0)==(row["raw_peak"][j]>1.+1.e-10)


def verify(doc):
    assert doc["inputs"]==g.sources()
    assert doc["gaptrace"]==g.trace()
    assert doc["names"]==list(g.NAMES)
    assert doc["reference"]=="V3" and doc["strength"]==3.
    assert doc["bank_sha256"]==g.bank.PIN==g.bank.digest(g.bank.samples())
    assert doc["centres"]==g.bank.N and doc["seed"]==g.bank.SEED
    assert doc["trust"]==list(g.LEVELS)==[100,75,50,25,0]
    ref=g.read("nullprobe")
    tables=doc["ordinary"]["results"]
    assert tuple(tables)==tuple(g.bank.CASES)
    for tag,levels in tables.items():
        assert list(levels)==list(map(str,g.LEVELS))
        assert levels["100"]["0"]==levels["100"]["1"]
        for k,phases in levels.items():
            assert set(phases)=={"0","1"}
            for s,row in phases.items():
                check_parts(row,g.bank.N*6)
                for group,r in row.items():
                    for field in ("stable","rgb_stable"):
                        assert r[field]==levels["100"]["0"][group][field]
                    if k=="100":
                        for key in METRICS:
                            assert r[key][:2]==r[key][2:4]
                if k in ("100","0"):
                    g.check_earlier(row,ref["results"][tag][f"trust{int(k)//100}_slot{s}"])
    assert set(doc["single"])=={"0","1","phase_change","phase_all"}
    for s in ("0","1"):
        check_parts(doc["single"][s],g.bank.N*6)
    check_parts(doc["single"]["phase_change"],g.bank.N)
    for key,levels in [("phases",g.LEVELS),("ramps",g.LEVELS[1:])]:
        data=doc["ordinary"][key]
        for values in ([data] if key=="phases" else [data["0"],data["1"]]):
            assert list(values)==list(map(str,levels))
            for item in values.values():
                assert item["n"]==g.bank.N
                for metric in ("new","rounded_peak","raw_peak","raw_over"):
                    assert item[metric][2:4]==item[metric][4:]
    assert max(doc["ordinary"]["phases"]["100"]["raw_peak"])==0
    return True


class TestProbe(unittest.TestCase):
    def test_results(self):
        self.assertTrue(verify(g.read("gapprobe")))

    def test_single(self):
        # Tabanı her iki faz için dolgu formülünden bağımsız kur.
        a=g.bank.samples().astype(float)/1020.
        x,p,q=a[:,:,1,1].transpose(1,0,2)
        for slot,f in enumerate((p-x,q-p)):
            b=g.single(a,slot)
            np.testing.assert_array_equal(a[:,0],b[:,0])
            np.testing.assert_allclose(b[:,2,1,1],np.clip(x+1.6*f,0.,1.),rtol=0.,atol=1.e-15)
            np.testing.assert_allclose(b[:,1,1,1],np.clip(x+(.6 if slot else 1.)*f,0.,1.),
                                       rtol=0.,atol=1.e-15)


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    unittest.main()
