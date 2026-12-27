"""Kesirli tanıkları üretim çözücüsünden ayrı değerlendir."""
from fractions import Fraction as F
import json
import math
import os
import unittest
import oraclebound as ob

ZERO=(0,0,0)
TARGETS=((1,0,0),(0,0,1),ZERO,(0,1,0))


def check_interval(pair,lower,upper):
    lo,hi=map(F,pair)
    assert 0<lo<hi and hi-lo<=F("2e-11")
    assert lo*lo<=lower<=upper<=hi*hi


def independent(g,limits,row):
    # Direct distance evaluation, including the Lagrangian at its unconstrained
    # minimizer. The geometric sphere-intersection routine is not called.
    def values(w):
        return [sum((w[i]-t[i])*(w[j]-t[j])*g[i][j]for i in range(3)for j in range(3))
                for t in TARGETS]

    cert=row["certificate"]
    l,m,k=map(F,cert["multipliers"])
    assert l>0 and m>0 and k==0 and 1+l-m-k>0
    y=tuple(d/(1+l-m-k)for d in (l,F(1),-m))
    r,s,t=limits
    n,x,q,b=values(y)
    dual=b+l*(n-r)+m*(s-x)+k*(t-q)
    w=tuple(map(F,cert["weights"]))
    assert sum(w)==1
    n,x,q,primal=values(w)
    assert n<=r and x>=s and q>=t
    assert 0<=primal-dual<F("1e-11")
    check_interval(cert["interval"],dual,primal)
    counter=tuple(map(F,row["q_counterexample"]["weights"]))
    n2,x2,q2,_=values(counter)
    assert n2<r and x2>s and q2<t
    for recorded,v in zip(row["optimum"],(n,x,q,primal),strict=True):
        assert abs(recorded-math.sqrt(v))<1.e-12
    assert abs(sum(row["price_squared"])-primal)<1.e-11
    assert abs(sum(row["orthogonal_squared"])-primal)<1.e-11
    assert row["price_squared"][2]==0 and row["q_slack"]>0.
    # Geometry independent of programme's expression for the tangent point.
    d=math.sqrt(values(TARGETS[0])[1])
    assert abs(row["minimum_n1"]+d-math.sqrt(s))<1.e-11
    assert row["q_at_minimum_n1"]>math.sqrt(t)
    return dual,primal


def verify(record):
    assert record["phase"]==0 and record["tiles"]==96
    assert record["gram_columns"]==[44,45,46]
    assert record["sha256"]=={**ob.PINS,"oraclebound.py":ob.digest(ob.D/"oraclebound.py")}
    assert set(record["solutions"])==set(ob.PINS)
    for source,conditions in record["solutions"].items():
        data=json.loads((ob.D/"evidence"/(source+".json")).read_text(),parse_float=F)
        assert data["styles"]==record["styles"]==list(ob.STYLES) and data["tiles"]==96
        grams=[[[F(b[i][j])for j in (44,45,46)] for i in (44,45,46)]for b in data["blocks"]]
        assert len(grams)==3
        mean=[[sum(g[i][j]for g in grams)/3 for j in range(3)] for i in range(3)]
        assert list(conditions)==["7.46","7.34"]
        for level,row in conditions.items():
            levels=(F(level)**2,F("14.03")**2,F("1.94")**2)
            _,p=independent(mean,levels,row["pooled"])
            lo=hi=F(0)
            relative=[]
            assert tuple(row["styles"])==ob.STYLES
            for g,name in zip(grams,ob.STYLES,strict=True):
                r=[v*g[i][i]/mean[i][i]for v,i in zip(levels,(0,2,2))]
                part=row["styles"][name]
                a,b=independent(g,r,part)
                lo+=a/3
                hi+=b/3
                relative.append(part["minimum_n1"]*math.sqrt(mean[0][0]/g[0][0]))
            check_interval(row["relative"]["interval"],lo,hi)
            assert p<lo and abs(row["relative"]["minimum_n1"]-max(relative))<1.e-12
            assert abs(row["relative"]["optimum"][3]-math.sqrt(hi))<1.e-12
    return True


class TestOracle(unittest.TestCase):
    def test_certificates(self):
        self.assertTrue(verify(json.loads(ob.OUT.read_text())))

    def test_reproduction(self):
        doc=ob.run()
        self.assertEqual(json.dumps(doc,indent=1,allow_nan=False)+"\n",ob.OUT.read_text())

    def test_reject_bad_dual_and_infeasible_witness(self):
        for field,changed in (("weights",["0","1","0"]),("multipliers",["1","0","0"]),
                              ("interval",["2.1","2.10000000001"])):
            doc=json.loads(ob.OUT.read_text())
            doc["solutions"]["stylebound"]["7.46"]["pooled"]["certificate"][field]=changed
            with self.assertRaises(AssertionError):
                verify(doc)


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if hasattr(os,"sched_getaffinity"):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    unittest.main()
