"""Tek gözlemin kısıtladığı iki artım. Bağımsız CPU hesabı. Yöntem çıktısı üretmez."""
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path

D=Path(__file__).resolve().parent
PINS={
    "wiretrace35":"bcb73eb06b9f222cb71d7cbc14c62f5f3796637f7c847aae2af3f75f03375c8e",
    "shadeprobe30":"62e25bde43da218ae45d7a05464517f7d86b0b47288b2362ea1e1238a8177934",
}


def solve(x,i,f):
    """Bir kanalda P,Q ve varsayımsal sınıf içindeki en kötü mutlak hata yarıçapı."""
    if not (0<=x<=1 and 0<=i<=1 and 0<=i+f<=1):
        raise ValueError("X, I ve I+F birim aralıkta olmalı")
    # İşareti değiştirerek yalnız artan yönde ilerle.
    if f<0:
        x,i=1-x,1-i
    m=abs(f)
    def lower(z):
        return z+max(0,m-abs(z-i))
    def upper(z):
        return min(1.,z+m)
    a,b=lower(x),upper(x)
    c,d=lower(a),upper(b)
    p,q=(a+b)*.5,(c+d)*.5
    radius=max((b-a)*.5,(d-c)*.5)
    if a<i<b:
        radius=max(radius,min(2*(i-a),2*(b-a)/3))
        # Düz parçanın sınırında eşdeğer çözümlerden birini tek yönde seç.
        minimum=max(a,b-radius,(d-radius+2*x)/3)
        p=max(minimum,min(p,a+radius*.5))
    q=max(lower(p),min(q,upper(p),3*p-2*x))
    if f<0:
        return 1-p,1-q,radius
    return p,q,radius


def constant(x,i,f):
    p=max(0,min(1,x+f))
    return p,max(0,min(1,p+f))


def allowed(x,i,f,p,q,tol=1e-10):
    """Gözlenen ve hedef iki artım aynı işaretli, tek 1-Lipschitz cevapla uyumlu mu?"""
    knots=((i,f),(x,p-x),(p,q-p))
    return (0<=x<=1 and 0<=i<=1 and -tol<=i+f<=1+tol and -tol<=p<=1+tol and -tol<=q<=1+tol
            and all(min(0,f)-tol<=a<=max(0,f)+tol for z,a in knots)
            and all(abs(a-b)<=abs(z-w)+tol for z,a in knots for w,b in knots))


def evaluates(d):
    return (d["goT"] and d["crest"] and not d["trust"] and not d["reuse"] and not d["paired"]
            and not d["accepted"] and not d["v4_valid"] and d["g_new"]>0 and d["v4_gap"]==0)


def eligible(name):
    data=(D/"evidence"/(name+".json")).read_bytes()
    if sha256(data).hexdigest()!=PINS[name]:
        raise ValueError(name)
    for row in json.loads(data)["records"]:
        for f in row["frames"]:
            e,c=f["event"],f["control"]
            if evaluates(e) and c["v4_valid"] and not c["goT"]:
                if c["x"]!=e["x"]:
                    raise ValueError("ortak merkez")
                yield (row["x"],row["y"],f["frame"]),e,c


def evaluate(loc,e,c):
    # Kontrol yalnız hata hesabında, modelin girdisi sadece X,I,F.
    args=list(zip(e["x"],e["input"],e["g_fresh"],strict=True))
    pq=[solve(*a) for a in args]
    predictions={"recorded":list(zip(e["first"],e["o"])),
                 "F":[constant(*a) for a in args],"minimax":[v[:2] for v in pq]}
    target=list(zip(c["first"],c["o"]))
    errors={k:[[255*(u-v) for u,v in zip(estimate,truth)]
               for estimate,truth in zip(y,target)] for k,y in predictions.items()}
    return dict(loc=loc,slot=e["slot"],args=args,model=pq,target=target,errors=errors,
                compatible=[allowed(*a,*b) for a,b in zip(args,target)])


def error_max(fields):
    return max(abs(x) for pair in fields for x in pair)


def totals(rows):
    if not rows:
        return {}
    out=dict(n=len(rows),compatible=[sum(r["compatible"][k] for r in rows) for k in range(3)])
    for name in ("recorded","F","minimax"):
        data=[r["errors"][name] for r in rows]
        sq=[[sum(x[k][j]**2 for x in data) for j in range(2)] for k in range(3)]
        rms=[sqrt(sum(v[j] for v in sq)/(3*len(rows))) for j in range(2)]
        peak=max(range(len(rows)),key=lambda k:error_max(data[k]))
        out[name]=dict(rms=rms,peak=error_max(data[peak]),location=rows[peak]["loc"],
                       channel_rms=[sqrt(sum(v)/(2*len(rows))) for v in sq])
    for name in ("recorded","F"):
        contrasts=[error_max(r["errors"]["minimax"])-error_max(r["errors"][name]) for r in rows]
        j=max(range(len(rows)),key=contrasts.__getitem__)
        out["vs_"+name]=dict(better=sum(v<0 for v in contrasts),worse=sum(v>0 for v in contrasts),
                             equal=contrasts.count(0),worst=contrasts[j],location=rows[j]["loc"])
    return out


def main():
    for name in PINS:
        rows=[evaluate(*s) for s in eligible(name)]
        for slot in (1,0):
            batch=[r for r in rows if r["slot"]==slot]
            if batch:
                print(name,slot,json.dumps(totals(batch)))
        if name=="wiretrace35":
            print("221,159",json.dumps(rows[0]))
            print("t=11",json.dumps(totals([r for r in rows if r["loc"][2]==11 and r["slot"]==1])))


if __name__=="__main__":
    main()
