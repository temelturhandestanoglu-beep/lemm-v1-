"""96 eğitim bölgesinde N3 uzaklığının ideal alt sınırı. Yalnız iki Gram kaydı."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from math import isqrt
import os
from pathlib import Path

D=Path(__file__).resolve().parent
OUT=D/"evidence/oraclebound.json"
PINS={
    "stylebound":"8cfc98001c6a0dc50474a805b3701e5517000f0a527a0d1e319319662518b6d8",
    "spectrumfit":"3cbbb58714e62807e88358976b65080aa983bb412adefa2573cf64c9878952a1"}
STYLES=("standard","natural","cinematic")
LEVELS=("7.46","7.34")
# Gram sütunları N1−Q, N3−Q ve X−Q. Q bu koordinatların başlangıcıdır.
A,B,C,O=((F(1),F(0),F(0)),(F(0),F(1),F(0)),(F(0),F(0),F(1)),(F(0),)*3)
TARGETS=(A,C,O,B)
PREC=40
DIGITS=11


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(key):
    path=D/("evidence/"+key+".json")
    assert digest(path)==PINS[key]
    doc=json.loads(path.read_text(),parse_float=F)
    assert doc["tiles"]==96 and doc["phase"]==0 and tuple(doc["styles"])==STYLES
    assert len(doc["blocks"])==3
    data=[]
    for block in doc["blocks"]:
        assert len(block)==48 and all(len(row)==48 for row in block)
        g=tuple(tuple(F(v) for v in row[44:47])for row in block[44:47])
        assert tuple(zip(*g))==g
        (a,b,c),(_,d,e),(_,_,h)=g
        assert a>0 and a*d>b*b and a*(d*h-e*e)-b*(b*h-c*e)+c*(b*e-d*c)>0
        data.append(g)
    return data


def pooled(blocks):
    return tuple(tuple(sum(g[i][j] for g in blocks)/3 for j in range(3))for i in range(3))


def root_floor(x,k=PREC):
    assert x>=0
    return isqrt(x.numerator*10**(2*k)//x.denominator)


def root(x):
    return F(root_floor(x),10**PREC)


def interval(lo,hi):
    assert 0<=lo<=hi and hi-lo<F("1e-11")
    l=root_floor(lo,DIGITS)
    h=root_floor(hi,DIGITS)+1
    assert l*l<=lo*10**(2*DIGITS) and hi*10**(2*DIGITS)<=h*h and h-l<=2
    def show(v):return str(v//10**DIGITS)+"."+str(v%10**DIGITS).zfill(DIGITS)
    return [show(l),show(h)]


def sub(u,v):
    return tuple(i-j for i,j in zip(u,v,strict=True))


def dot(g,u,v):
    return sum(u[i]*g[i][j]*v[j]for i in range(3)for j in range(3))


def squared(g,u,v=O):
    w=sub(u,v)
    return dot(g,w,w)


def limits(g,pool,n1):
    return (F(n1)**2*g[0][0]/pool[0][0],F("14.03")**2*g[2][2]/pool[2][2],
            F("1.94")**2*g[2][2]/pool[2][2])


def active(g,r2,s2,goal=B):
    # Coordinates relative to N1; u points to X and v to N3.
    u,v=sub(C,A),sub(goal,A)
    d=squared(g,u)
    p=dot(g,v,u)
    h=(r2+d-s2)/2
    k2=r2-h*h/d
    b2=squared(g,v)-p*p/d
    assert k2>0 and b2>0
    curvature=root(b2/k2)
    mu=round((p-curvature*h)/d,25)
    lam=round(curvature-1+mu,25)
    assert 1+lam-mu>0
    if goal==B:assert min(lam,mu)>0
    return lam,mu


def cert(g,budget):
    r2,s2,t2=budget
    # For every feasible y, the Lagrangian minimum bounds ||y−N3||² below.
    a,b=active(g,r2,s2)
    alpha=1+a-b
    linear=(a,F(1),-b)
    dual=g[1][1]+a*(g[0][0]-r2)+b*(s2-g[2][2])-squared(g,linear)/alpha
    # Strictly feasible rational witness. Only this construction uses an inward margin.
    eps=F("1e-13")
    l,m=active(g,r2-eps,s2+eps)
    w=tuple(t/(1+l-m) for t in (l,F(1),-m))
    primal=tuple(squared(g,w,c)for c in TARGETS)
    assert sum(w)==1 and primal[0]<r2 and primal[1]>s2 and primal[2]>t2
    proof=dict(multipliers=list(map(str,(a,b,F(0)))),weights=list(map(str,w)),
               curvature=float(alpha),gap_squared=float(primal[3]-dual),
               interval=interval(dual,primal[3]))
    return w,dual,primal,proof


def radii(values):
    return [float(root(t))for t in values]


def analyse(g,pool,level):
    budget=limits(g,pool,level)
    r,s,t=map(root,budget)
    w,lower,dist,proof=cert(g,budget)
    # Cost if only N1 is binding. Removing X leaves the Q floor satisfied.
    d=root(squared(g,B,A))
    y1=(1-r/d,r/d,F(0))
    first=[root(squared(g,y1,p))for p in TARGETS]
    assert d>r and first[1]<s and first[2]>t
    assert squared(g,B,C)>budget[1] and squared(g,B)>budget[2]
    # Minimum admissible N1 radius from the triangle inequality. The same
    # point also satisfies the Q constraint, proving sharpness for these records.
    length=root(squared(g,C,A))
    minimum=s-length
    at_min=(1+minimum/length,F(0),-minimum/length)
    assert minimum>0 and squared(g,at_min)>budget[2]
    relative=minimum/root(g[0][0]/pool[0][0])
    # Q is slack at the optimum but is not implied by the two other constraints.
    l,m=active(g,budget[0]-F("1e-10"),budget[1]+F("1e-10"),O)
    counter=(l/(1+l-m),F(0),-m/(1+l-m))
    qdist=tuple(squared(g,counter,target)for target in TARGETS)
    assert qdist[0]<budget[0] and qdist[1]>budget[1] and qdist[2]<budget[2]
    # Unit projections of Y−N3. Nonorthogonal components must not be added.
    move=sub(w,B)
    projection=[float(dot(g,move,sub(c,B))/root(squared(g,c,B)))for c in (A,C,O)]
    # Orthogonal axes N3→N1 and the perpendicular part of N3→X.
    along=dot(g,move,sub(A,B))**2/squared(g,A,B)
    costs=[(d-r)**2,dist[3]-(d-r)**2,F(0)]
    info=dict(limits=radii(budget),at_N3=radii([squared(g,B,p)for p in TARGETS]),
              n1_alone=list(map(float,first)),optimum=radii(dist),certificate=proof,
              price_squared=list(map(float,costs)),
              projections=projection,orthogonal_squared=list(map(float,(along,dist[3]-along,F(0)))),
              x_deficit_at_n1=float(s-first[1]),q_slack=float(root(dist[2])-t),
              q_counterexample=dict(weights=list(map(str,counter)),rms=radii(qdist)),
              minimum_n1=float(minimum),minimum_relative_n1=float(relative),
              q_at_minimum_n1=float(root(squared(g,at_min))))
    return info,lower,dist,w


def solve(blocks):
    pool=pooled(blocks)
    data={}
    for level in LEVELS:
        main,_,_,weights=analyse(pool,pool,level)
        styles={}
        lower=F(0)
        sums=[F(0)]*4
        for name,g in zip(STYLES,blocks,strict=True):
            info,lb,dist,_=analyse(g,pool,level)
            info["pooled_point"]=radii([squared(g,weights,c)for c in TARGETS])
            styles[name]=info
            lower+=lb/3
            sums=[a+b/3 for a,b in zip(sums,dist,strict=True)]
        assert sums[0]<F(level)**2 and sums[1]>F("14.03")**2 and sums[2]>F("1.94")**2
        assert sums[3]>=F(main["certificate"]["interval"][0])**2
        data[level]=dict(pooled=main,styles=styles,relative=dict(
               optimum=radii(sums),interval=interval(lower,sums[3]),
               minimum_n1=max(v["minimum_relative_n1"]for v in styles.values())))
    return data


def run():
    a,b=(load(k)for k in PINS)
    mismatch=max(abs(x-y) for g,h in zip(a,b) for u,v in zip(g,h)for x,y in zip(u,v))
    assert mismatch<F("1e-10")
    solutions={k:solve(blocks)for k,blocks in zip(PINS,(a,b))}
    for level in LEVELS:
        for scope in ("pooled","relative"):
            x,y=[s[level][scope]["optimum"][3]for s in solutions.values()]
            assert abs(x-y)<1.e-10
    return dict(phase=0,tiles=96,styles=STYLES,gram_columns=[44,45,46],gram_order=["N1-Q","N3-Q","X-Q"],
                rms_order=["N1","X","Q","N3"],constraint_order=["N1","X","Q"],
                sha256={**PINS,"oraclebound.py":digest(Path(__file__))},max_gram_delta=float(mismatch),
                solutions=solutions)


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if hasattr(os,"sched_getaffinity"):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    doc=run()
    encoded=json.dumps(doc,indent=1,allow_nan=False)+"\n"
    if args.check:
        assert OUT.read_text()==encoded
    else:
        OUT.write_text(encoded)
    for level,item in doc["solutions"]["stylebound"].items():
        print(level,item["pooled"]["certificate"]["interval"],item["relative"]["interval"])
