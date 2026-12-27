"""Yerleşmiş 3,00 merkezindeki ışık ve renk bileşenlerini ayrı kestir."""
import os
for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","BLIS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
import argparse
from pathlib import Path
import hashlib
import itertools
import json
import math
import numpy as np
from PIL import Image
from rgbprojection import protect

D = Path(__file__).resolve().parent
OUT = D/"evidence/umber28.json"
STYLES = ("standard","natural","cinematic")
PINS = {"../koruma/pins.json":"19c83b4264ec1e6b7647f04cfc72491a30d761da69ab0f7ec846fc4f35cbd49f",
        "rgbprojection.py":"f11b8e2f9873ad43be8a37d021937b4bbd49c5af12bd292e295f513daae150cc"}
BASE = {"evidence/still27.json":"70b31000d75df71b757696b5993a3daaebe4aec061220043dbc5a4c1f2683a0a",
        "orchardmodel.py":"4735c2d770ff1f9e76e56cca601aa239cfcd665320ac1b50c2148b1f7ce971d9",
        "orchardplan.py":"24a9a7acc8ead78b2d793e0455a71c306b7e2132602cd3da2b616bba41696393",
        "evidence/regiontail.json":"3b62044a243ae06e759509b55b41d33a8f5340d15e3c4c23f21cd3cb170961c4"}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(pins):
    for path,pin in pins.items():
        need(sha(D/path)==pin,path)


def group(path,style,phase):
    # Bir piksellik çerçeve aynı 120x120 bloğun içinde kalır.
    ids = np.asarray([t for t in range(128) if (2*(t//16)+t%16)%4==phase])
    pins = json.loads((D/"../koruma/pins.json").read_text())
    def crop(im,k,t):
        y,x = 197+120*(t//16),5+120*(t%16)+k*1920
        return np.asarray(im.crop((x,y,x+110,y+110)))
    data = {}
    for passno,cols in enumerate(((0,1,2),(0,1),(0,2)),1):
        imfile = path/f"witcher3_{style}_{passno}pass.jpg"
        need(sha(imfile)==pins[imfile.name],str(imfile))
        with Image.open(imfile) as im:
            need(im.mode=="RGB" and im.size==(5760,1170),"JPEG girdi")
            for k in cols:
                data[passno,k] = np.stack([crop(im,k,t) for t in ids])/255.
    u = data[1,0]
    need(np.array_equal(u,data[2,0]) and np.array_equal(u,data[3,0]),"ortak X")
    ring = .25*(u[:,1:-1,:-2]+u[:,1:-1,2:]+u[:,:-2,1:-1]+u[:,2:,1:-1])
    return ids,[data[k][:,1:-1,1:-1].copy() for k in ((1,0),(1,1),(2,1),(1,2),(3,2))]+[ring]


def mu(v):
    return v.mean(-1,keepdims=True)


def split(v):
    l = mu(v)
    return l,v-l


def features(x,p,q,ring):
    """Girişler 0..1, çıktı RGB8 kodları. Nötr ve ortalaması sıfır sütun blokları."""
    a,b = 255*(p-x),255*(q-p)
    s,t = a+b,b-a
    xc = 255*split(x)[1]
    d = 1/(1+(255*mu(x)/32)**2)
    r = 3*mu(xc*xc)
    neutral = 324/(324+r)
    energy = mu(a*a+b*b)
    gate = energy/(energy+4)
    high = energy/(energy+256)
    h = 255*(x-ring)
    bend = s*abs(s)/(abs(s)+8+255*x)
    v = [s,t,d*s,d*t,neutral*s,high*s,high*t,bend]
    # Doğrusal olmayanlık ve JPEG gürültüsü için iki geçişten ortak işaret.
    agree = mu(a*b)/(energy+4)
    knee = 64/(64+mu(s*s))
    sat = 1/(1+(255*mu(x)/96)**2)
    v += [s*agree,t*agree,s*knee,t*knee,s*sat,abs(t),abs(s),s*high*d]
    light = [mu(u) for u in v]+[s[...,1:2]-mu(s),t[...,1:2]-mu(t),mu(xc*s)/(16+255*mu(x)),s[...,0:1]-mu(s),t[...,0:1]-mu(t),mu(xc*t)/(16+255*mu(x))]
    colour = [split(u)[1] for u in v]+[xc*gate,xc*high,xc*d*gate,xc*mu(s)/(16+255*mu(x))]
    # Uzamsal terimler yalnız güncel görüntünün dört eksen komşusuna bakar.
    fine = gate*h/(1+mu(abs(h))/16)
    l,c = split(fine)
    return (np.concatenate([*light,l,d*l],axis=-1),
            np.stack([*colour,c,d*c],axis=-1))


def gram(batch):
    x,p,q,n1,n3,ring = batch
    light,colour = features(x,p,q,ring)
    labels = [split(u*255) for u in (q-x,n1-q,n3-q)]
    dark = x@np.array([.25,.50,.25])<=.105
    edge = np.max(abs(x-ring),axis=-1)>=5/255.
    mask = dark.astype(float)+4*(dark&edge)
    def sq(matrix,weighted):
        if weighted: matrix=matrix*np.sqrt(mask).reshape((*mask.shape,)+(1,)*(matrix.ndim-mask.ndim))
        a = matrix.reshape(-1,matrix.shape[-1])
        return a.T@a/len(a)
    out = []
    for weighted in (False,True):
        a = sq(np.concatenate([light,*[u for u,v in labels]],axis=-1),weighted)
        b = sq(np.concatenate([colour,*[v[...,None] for u,v in labels]],axis=-1),weighted)
        nl,nc = len(a)-3,len(b)-3
        g = np.zeros((nl+nc+3,)*2)
        for off,n,z in ((0,nl,a),(nl,nc,b)):
            ix = np.r_[off:off+n,-3:0]
            g[np.ix_(ix,ix)] += z
        out.append(g)
    return np.array(out),nl,nc


def solve(g,r,goal_x,cap_n1,focus=0.,mix=0.):
    """Düzeltme normunu sabitle. İki yarı uzayın etkin olma durumlarını karşılaştır."""
    g,H = g[0],focus*g[1]
    A,B = g[:-3,:-3],g[:-3,-3:]
    # Gram matrisinde özdeğerleri küçük veya sıfır yönleri bırak.
    scale,U = np.linalg.eigh(A)
    good = scale>scale.max()*1e-11
    Z = U[:,good]/np.sqrt(scale[good])
    s,w,v = (Z.T@B).T
    rows = np.stack([s,w])
    L = Z.T@H[:-3,:-3]@Z
    v += Z.T@((1-mix)*H[:-3,-1]+mix*H[:-3,-2])
    bounds = np.array([goal_x**2-g[-3,-3]-r*r,g[-2,-2]+r*r-cap_n1**2])/2
    best = None
    for flags in itertools.product([False,True],repeat=2):
        mask = list(flags)
        J = rows[mask]
        inv = np.linalg.pinv(J)
        c = inv@bounds[mask]
        dist = r*r-c@c
        if dist<=0: continue
        V = np.linalg.svd(J,full_matrices=True)[2][len(J):].T
        val,D = np.linalg.eigh(V.T@L@V)
        basis = V@D
        a = basis.T@(v-L@c)
        lam = val-val[0]
        low,high = 0.,np.linalg.norm(a)/math.sqrt(dist)
        if high==0: continue
        for _ in range(64):
            mid = (low+high)/2
            if np.sum((a/(lam+mid))**2)>dist: low=mid
            else: high=mid
        y = c+basis@(a/(lam+high))
        if abs(y@y-r*r)>1e-8: continue
        if np.min(rows@y-bounds)<-1.e-8:
            continue
        merit = v@y-.5*(y@L@y)
        if best is None or merit>best[0]:
            best = (merit,flags,Z@y)
    if best is None:
        return None
    return best[1:]


def output(x,p,q,ring,w):
    light,colour = features(x,p,q,ring)
    return predict(light,colour,q,w)


def predict(light,colour,q,w):
    m = light.shape[-1]
    k = np.asarray(w)
    d = (light@k[:m])[...,None]+(colour@k[m:])
    return q+protect(q,d/255.)


def rgb8(y):
    return np.rint(y.astype("f2").astype("f8")*255)/255.


RULES = {"equal":(0.,0.),"shade":(.5,0.),"umber":(1.,0.),"tandem":(1.,.25)}
DESIGN = (1.96,14.05,7.44)
FIELDS = ("X","P","Q","N1","N3","dark","edge","color","dark_N1","edge_N1")
TRAIN = (0,)
KNOWN = (3,2,1)


def fit(path):
    check(PINS)
    grams = [gram(group(path,s,0)[1]) for s in STYLES]
    G = sum(g/3 for g,nl,nc in grams)
    result = {}
    for name,params in RULES.items():
        active,w = solve(G,*DESIGN,*params)
        e = G[0]
        q2 = w@e[:-3,:-3]@w
        x2 = q2+2*w@e[:-3,-3]+e[-3,-3]
        n1 = q2-2*w@e[:-3,-2]+e[-2,-2]
        n3 = q2-2*w@e[:-3,-1]+e[-1,-1]
        need(abs(q2-DESIGN[0]**2)<1e-8 and x2>=DESIGN[1]**2-1e-8 and n1<=DESIGN[2]**2+1e-8,"ham kısıt")
        result[name] = dict(active=active,raw=dict(X=x2**.5,Q=q2**.5,N1=n1**.5,N3=n3**.5),
                            weights=(np.rint(w*8192)/8192).tolist())
    return dict(phase=0,tiles=96,light=grams[0][1],colour=grams[0][2],design=DESIGN,rules=RULES,results=result)


def metrics(y,batch):
    x,p,q,n1,n3,h = batch
    need(np.isfinite(y).all() and np.min(y)>=-1e-10 and np.max(y)<=1+1e-10,"RGB kutusu")
    dark = x@np.array([.25,.50,.25])<=.105
    edge = dark & (np.max(abs(x-h),axis=-1)>=5/255.)
    v = rgb8(y)
    err = 255*(v-n3)
    r = 255*(v-n1)
    rms = lambda d:float(np.sqrt(np.mean(d*d)))
    out = {k:rms(255*(v-u)) for k,u in zip(FIELDS[:5],batch[:5],strict=True)}
    out.update(dark=rms(err[dark]),edge=rms(err[edge]),dark_N1=rms(r[dark]),edge_N1=rms(r[edge]),
               color=rms((err[...,[0,2]]-err[...,1:2])[dark]),dark_count=int(dark.sum()),edge_count=int(edge.sum()))
    for key,e in (("N1",r),("N3",err)):
        out["tile_"+key] = np.sqrt((e*e).mean((1,2,3))).tolist()
        for suffix,mask in (("",slice(None)),("_dark",dark),("_edge",edge)):
            common,colour = split(e[mask])
            out[key+suffix+"_neutral2"] = float(np.mean(common**2))
            out[key+suffix+"_colour2"] = float(np.mean(colour**2))
    out["clip"] = int(np.count_nonzero(((v==0)|(v==1)) & (q>0) & (q<1)))
    need(np.array_equal(v==0,q==0) and np.array_equal(v==1,q==1),"Q uç noktaları")
    out["rgb8"] = hashlib.sha256(np.rint(v*255).astype("u1").tobytes()).hexdigest()
    return out


def summarize(groups):
    entries = {}
    for name in groups[0]["values"]:
        rows = [g["values"][name] for g in groups]
        part = entries[name] = {k:math.sqrt(sum(u[k]**2 for u in rows)/len(rows)) for k in FIELDS}
        for k in rows[0]:
            if k.endswith("2"):
                part[k] = sum(u[k] for u in rows)/len(rows)
        for key in ("N1","N3"):
            for suffix,raw in (("",key),("_dark","dark"),("_edge","edge")):
                field = raw+("_N1" if suffix and key=="N1" else "")
                need(abs(part[field]**2-part[key+suffix+"_neutral2"]-part[key+suffix+"_colour2"])<1e-9,"ortogonal toplam")
        part["clip"] = sum(u["clip"] for u in rows)
        for target in ("N1","N3"):
            for control in ("cpu_plum","V3"):
                if control=="V3" and not all("prior" in g for g in groups):
                    continue
                tag = "tile_"+target
                items = []
                for g in groups:
                    base = g["prior"] if control=="V3" else g["values"][control]
                    for i,a,b in zip(g["ids"],g["values"][name][tag],base[tag],strict=True):
                        items.append((g["style"]+"/"+str(i),a,b))
                delta = np.array([a*a-b*b for i,a,b in items])
                k,a,b = max(items,key=lambda row:row[1]-row[2])
                higher = [i for i,a,b in items if a*a>b*b+1e-9]
                part[target+"_vs_"+control] = dict(worse=len(higher),ids=higher,lower=int((delta< -1e-9).sum()),
                                                    worst=dict(site=k,value=a,reference=b,delta=a-b))
    return entries


def frozen_control(batch):
    # Yalnız karşılaştırma. Eğitim ve yeni yöntemler bu yordamı çağırmaz.
    import orchardmodel as orchard
    x,p,q = batch[:3]
    return q+protect(q,orchard.centres(x,p,q)["fork"])


def evaluate(path,fit_result,phases):
    groups = []
    for style in STYLES:
        for phase in phases:
            ids,batch = group(path,style,phase)
            x,p,q,_,_,h = batch
            A,B = features(x,p,q,h)
            images = {k:predict(A,B,q,row["weights"]) for k,row in fit_result["results"].items()}
            del A,B
            images["cpu_plum"] = frozen_control(batch)
            groups.append(dict(style=style,phase=phase,ids=ids.tolist(),
                               values={k:metrics(y,batch) for k,y in images.items()}))
            print(style,phase,flush=True)
    # Yalnız eski ölçülerin karşılaştırması. Önceki V3 modeli ve görüntüsü kullanılmaz.
    if phases==KNOWN:
        old = json.loads((D/"evidence/still27.json").read_text())
        for g,c in zip(groups,old["groups"],strict=True):
            need(all(g[k]==c[k] for k in ("style","phase","ids")),"bölge sırası")
            row = g["values"]["cpu_plum"]
            ref = c["stored"]["cpu_plum"]
            need(all(abs(row[k]-ref[k])<1.e-10 for k in ("N1","N3","dark","edge","color")),"Plum kontrol")
            for k in ("tile_N1","tile_N3"):
                need(np.max(abs(np.array(row[k])-ref[k]))<1.e-10,"Plum bölge kontrol")
            need(ref["clip8"]==row["clip"]==0,"uç değerler")
            g["prior"] = {k:c["stored"]["V3"][k] for k in ("tile_N1","tile_N3")}
    all_rows = summarize(groups)
    styles = {s:summarize([g for g in groups if g["style"]==s]) for s in STYLES}
    for row in all_rows.values():
        if phases==TRAIN:
            row["constraints"] = {"N1":row["N1"]<=7.46,"X":row["X"]>=14.03,"Q":row["Q"]>=1.94}
        else:
            ref = old["test"]["stored"]["V3"]
            row["constraints"] = {k:row[k]<=ref[k] for k in ("N1","N3","dark","edge","color")}
            row["constraints"].update(clip=row["clip"]==0,tiles_N1=row["N1_vs_V3"]["worse"]==0,
                                      tiles_N3=row["N3_vs_V3"]["worse"]==0)
    return dict(groups=groups,summary=all_rows,styles=styles)


def run(folder):
    plan = fit(folder)
    check(BASE)
    train = evaluate(folder,plan,TRAIN)
    known = evaluate(folder,plan,KNOWN)
    pins = {**PINS,**BASE,**{k:v for k,v in json.loads((D/"../koruma/pins.json").read_text()).items() if k.endswith(".jpg")},
            "umber28.py":sha(D/"umber28.py")}
    return dict(strength=3.,storage="FP16_RGB8",numpy=np.__version__,sources=pins,
                plan=plan,train=train,known=known)


def main():
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("data",type=Path)
    cmd.add_argument("--record",action="store_true")
    args = cmd.parse_args()
    doc = run(args.data)
    text = json.dumps(doc,allow_nan=False,separators=(",",":"))+"\n"
    if args.record:
        with OUT.open("x") as f:
            f.write(text)
    need(OUT.read_text()==text,"kayıt farklı")
    print(sha(OUT))


if __name__=="__main__":
    main()
