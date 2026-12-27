"""Beş açık grubun aynı fiziksel adreslerinde kayıp yoğunluğu. Yalnız eski RGB8 kayıtları."""
import os
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import gladesurface
import review31 as previous

D = Path(__file__).resolve().parent
OUT = D/"evidence/patchrisk32.json"
PIN = "9040d6e500d049c67b05ac87a409e711cd4ddd62213946fec12730c2acf8bbf3"
RUNS = (("pinion31", "pinion31_old", gladesurface),
        ("cam31a/run", "pinion31_camera", previous.r.s.P),
        ("rb31a/run", "rb31a_score", previous.r.m.rb.B),
        ("fener31a/run", "fener31a_score", previous.lantern27),
        ("harbor31a/run", "harbor31a_score", previous.h.B))
KEYS = ("V3", "shuttle", "pinion")
K = 100


def require(condition, label):
    if not condition:
        raise ValueError(label)


def signed(pair):
    require(pair.dtype == np.uint8 and pair.shape[:2] == (2,6) and pair.shape[-1] == 3, "RGB8")
    return pair[0].astype(np.int32)-pair[1]


def square(a):
    return (a*a).sum(-1)


def energy(residual):
    return square(np.diff(residual,axis=0))


def terms(v,p):
    """Artışın sol uç, sağ uç ve iki uç arasındaki iç çarpım terimleri."""
    error = square(p)-square(v)
    interaction = 2*((v[:-1]*v[1:]).sum(-1)-(p[:-1]*p[1:]).sum(-1))
    return np.stack((error[:-1],error[1:],interaction))


def windows(xyz):
    """Tam 5×5 pencereler, açılma kareleri eşit. Satır-major sırada."""
    x,y,t = xyz.astype(np.int64).T
    require(len(x)>0 and x.min()>=0 and y.min()>=0 and t.min()>0, "merkezler")
    lookup = np.full((y.max()+5,x.max()+5),-1,np.int32)
    lookup[y+2,x+2] = np.arange(len(x))
    require((lookup>=0).sum()==len(x), "yinelenen merkez")
    j = np.stack([lookup[y+i,x+k] for i in range(5) for k in range(5)],axis=1)
    valid = (j>=0).all(1) & (t[j]==t[:,None]).all(1)
    return j[valid]


def tile_sum(a,j):
    return a[:,j].sum(-1)


def positive(a):
    return np.maximum(a,0)


def total(a):
    return int(a.sum())


def budget(d):
    return dict(n=d.size,loss=total(d>0),gain=total(d<0),harm=total(positive(d)),benefit=total(positive(-d)))


def distribution(d):
    a = d[d>0]
    if not len(a):
        return dict(q=[],peak=0)
    indices = [(k*len(a)-1)//1000 for k in (500,900,990,999)]
    return dict(q=np.partition(a,indices)[indices].tolist(),peak=int(a.max()))


def compare(n,s,p):
    """V3, Shuttle ve Pinion arasında aynı adres ve aynı zaman."""
    d = p-n
    hit = p<s
    return {**budget(d),**distribution(d),**{key:total(value) for key,value in dict(
        pinion=p,v3=n,shuttle=s,vs_prior_lower=hit,vs_prior_higher=p>s,
        still_worse=hit&(d>0),still_harm=d[hit&(d>0)],rescued=hit&(s>n)&(p<=n),
        unchanged_loss=(p==s)&(d>0),prior_harm=positive(s-n)).items()}}


def attribution(d,basis,labels):
    require(np.array_equal(basis.sum(0),d), "uçların toplamı")
    loss = d>0
    result = {}
    for k,mask in labels.items():
        take = np.broadcast_to(mask,d.shape)
        i = loss & take
        result[k] = {**budget(d[take]),"terms":[total(x[i]) for x in basis]}
    require(sum(z["n"] for z in result.values()) == d.size and
            np.all(sum(np.broadcast_to(x,d.shape).astype(np.uint8) for x in labels.values())==1),
            "ayrık etiketler")
    return result


def direction(v,p,d,basis,j=None):
    """Artık uzunluğu değişimi ile açısal katkı. 5×5 için tek 75 bileşenli vektör."""
    def parts(z):
        q = square(z)
        inside = (z[:-1]*z[1:]).sum(-1)
        if j is not None:
            q = tile_sum(q,j)
            inside = tile_sum(inside,j)
        r = np.sqrt(q)
        radial = np.diff(r,axis=0)**2
        angular = 2*(r[:-1]*r[1:]-inside)
        require(angular.min()>-1e-7,"Cauchy")
        return radial,angular
    a,b = parts(v)
    c,e = parts(p)
    radial,angular = c-a,e-b
    require(np.max(abs(radial+angular-d))<1e-7,"yön özdeşliği")
    high,low = radial-angular>1e-7,angular-radial>1e-7
    improves = (basis[0]<=0)&(basis[1]<=0)
    return {name:budget(d[hit]) for name,hit in
            (("radial",high),("angular",low),("tie",~(high|low)),
             ("radial_neither",high&improves),("angular_neither",low&improves),
             ("tie_neither",~(high|low)&improves))}


def coverage(d,j,w):
    counts = np.bincount(j.ravel(),minlength=d.shape[1])
    exposed = np.stack([np.bincount(j[h>0].ravel(),minlength=d.shape[1]) for h in w])
    require(np.all(exposed<=counts), "pencere sayımı")
    table = dict(outside=np.broadcast_to(counts==0,d.shape),hidden=(counts>0)&(exposed==0),
                 visible=exposed>0)
    return {key:budget(d[val]) for key,val in table.items()}


def regime(d,j,w):
    """Bir piksel tüm pozitif katkının yarısından fazlasını taşıyor mu?"""
    area = positive(d[:,j])
    single = 2*area.max(-1)>area.sum(-1)
    pixels = (area>0).sum(-1)
    return dict(dominant=budget(w[single]),distributed=budget(w[~single]),
                positive_pixels=total(pixels[w>0]),mixed=total((w>0)&(d[:,j].min(-1)<0)),
                gross=total(area[w>0]),concentration_by_count=[
                    [int(n),total((pixels==n)&(w>0)),total(w[(pixels==n)&(w>0)])]
                    for n in np.unique(pixels[w>0])])


def phase_stats(d,xyz,j,w):
    """25 ayrı başlangıç. Her geçiş ve başlangıçta bir piksel en çok bir kez kullanılır."""
    cx,cy,_ = xyz[j[:,12]].T
    grid = (cx%5)+5*(cy%5)
    rows = []
    mass = tile_sum(positive(d),j)
    for k in range(25):
        sel = grid==k
        require(np.unique(j[sel]).size==25*int(sel.sum()),"örtüşme")
        row = budget(w[:,sel])
        row["inside_harm"] = total(mass[:,sel])
        single = 2*d[:,j[sel]].max(-1)>mass[:,sel]
        row["distributed_harm"] = total(positive(w[:,sel])[~single])
        require(row["harm"]<=row["inside_harm"]<=total(positive(d)),"risk üst sınırı")
        rows.append(row)
    require(all(sum(row[k] for row in rows)==v for k,v in budget(w).items()),"25 başlangıç")
    return rows


def surface(suite,group,case,xyz):
    if group=="orchard":
        return {case.split("/")[0]:np.ones(len(xyz),bool)}
    masks = suite.groups(case)
    if group=="plates":
        key = case.split("/")[0]
        names = {"step":("low","edge","high"),"inlay":("base","warm","cool","joint"),
                 "strand":("base","wire","strip","crossing")}[key]
        return {key+"/"+k:masks[k] for k in names}
    names = ("flat","gaps","wire","blue","red") if group=="fringe" else ("dark","line","grain")
    return {k:masks[k] for k in names}


def middle(d,n):
    """En büyük n pozitif değer. Eşitlikte önce yaş sonra merkez sırası."""
    z = d.ravel()
    idx = np.flatnonzero(z>0)
    if len(idx)>n:
        threshold = np.partition(z[idx],-n)[-n]
        idx = idx[z[idx]>=threshold]
    order = idx[np.argsort(-z[idx],kind="stable")[:n]]
    return list(zip(*np.unravel_index(order,d.shape),strict=True))


def event(group,case,x,y):
    """Yalnız çift saçakta hareket kılavuzu ikizleri ve bilinen tam sayı kayması eşlenir."""
    if group=="fringe":
        case,path = case.split("/")
        dx,dy = RUNS[2][2].offset(path)
        x,y = x-dx,y-dy
    return group+"/"+case,x,y


def witnesses(g,tag,xyz,j,d,labels):
    rows = []
    case = tag.split("/",1)[1]
    for i,k in middle(d,K):
        index = k if j is None else j[k,12]
        x,y,t = map(int,xyz[index])
        s,u,v = event(g,case,x,y)
        site, = [key for key,z in labels.items() if z[index]]
        rows.append(dict(case=g+"/"+tag,site=site,x=x,y=y,frame=t+int(i)+1,age=int(i)+2,
                         delta=int(d[i,k]),canonical=[s,u,v,t+int(i)+1]))
    return rows


def repeated(rows,radius):
    """Sabit ilk K konumun piksel desteğini birleştir. Ağ eşleşmesi yalnız geometri içindir."""
    rows = sorted(rows,key=lambda z:-z["delta"])[:K]
    def summarize(canonical):
        seen,centres,kept = set(),set(),set()
        disjoint = 0
        for row in rows:
            key,x,y,t = row["canonical"] if canonical else (row["case"],row["x"],row["y"],row["frame"])
            centres.add((key,x,y,t))
            pixels = {(key,x+dx,y+dy,t) for dx in range(-radius,radius+1) for dy in range(-radius,radius+1)}
            seen.update(pixels)
            if pixels.isdisjoint(kept):
                kept.update(pixels)
                disjoint += 1
        return dict(centres=len(centres),unique_support=len(seen),greedy=disjoint)
    return dict(top=rows,raw=summarize(False),canonical=summarize(True))


def aggregate(rows):
    """Sayımlar ve imzalı katkılar toplanabilir. Yüzdelikleri bu yordamda kullanma."""
    result = {}
    for key in rows[0]:
        v = [row[key] for row in rows]
        result[key] = sum(v) if isinstance(v[0],int) else [sum(q) for q in zip(*v,strict=True)]
    return result


def fold(records):
    out = {}
    for key in ("pixel","patch"):
        out[key] = aggregate([{k:v for k,v in z[key].items() if k not in ("q","peak")} for z in records])
        out[key]["peak"] = max(z[key]["peak"] for z in records)
    out["grids"] = [aggregate(list(t)) for t in zip(*(z["grids"] for z in records),strict=True)]
    for key in ("coverage","endpoint","patch_endpoint","age","patch_age","colour_step","surface","patch_surface",
                "composition","direction","patch_direction"):
        bins = defaultdict(list)
        for z in records:
            for k,v in z[key].items():
                bins[k].append(v)
        out[key] = {k:aggregate(rows) for k,rows in bins.items()}
    out["regime"] = {k:aggregate([z["regime"][k] for z in records]) for k in ("dominant","distributed")}
    return out


def digest(a):
    return sha256(np.ascontiguousarray(a)).hexdigest()


def colour(a):
    z = a[0].astype(np.int32)
    return np.abs(np.diff(z[...,::2]-z[...,1:2],axis=0)).max(-1)


def agebins(d):
    return {str(i+2):budget(x) for i,x in enumerate(d)}


def analyse(group,tag,suite,pairs,old,new,expected):
    case = tag.split("/",1)[1]
    xyz = suite.coordinates(case)
    j = windows(xyz)
    require(len(xyz)==expected["n"]==new["n"]==old["n"] and len(j)==new["patches"],"adresler")
    residuals,energies = [],[]
    for key in KEYS:
        doc = old if key=="shuttle" else new
        a = pairs[key]
        require(a.shape==(2,6,len(xyz),3) and digest(a)==doc["sha"][key],key)
        r = signed(a)
        residuals.append(r)
        energies.append(energy(r))
        require(energies[-1].sum(1).tolist()==doc["scores"][key]["all"]["movement"],"yaş toplamı")
    require(np.array_equal(pairs["shuttle"][1],pairs["pinion"][1]),"temiz eş")
    v,s,p = energies
    d = p-v
    patches = [tile_sum(z,j) for z in energies]
    w = patches[2]-patches[0]
    pixel = compare(v,s,p)
    patch = compare(*patches)
    require(pixel["vs_prior_lower"]==sum(expected["changes"]["pinion"]["energy"]["lower"])
            and pixel["vs_prior_higher"]==0, "Shuttle farkı")
    labels = {group+"/"+k:z for k,z in surface(suite,group,case,xyz).items()}
    ids = np.stack(list(labels.values())).argmax(axis=0)
    mixed = np.ptp(ids[j],axis=1)>0
    a,b = residuals[0],residuals[2]
    basis = terms(a,b)
    grouped = np.array([tile_sum(z,j) for z in basis])
    jump = (colour(pairs["V3"])==0) & (colour(pairs["pinion"])>1)
    require(total(jump)==expected["values"]["pinion"]["steps"],"renk sıçraması")
    points,boxes = witnesses(group,tag,xyz,None,d,labels),witnesses(group,tag,xyz,j,w,labels)
    for kind,rows in (("pixel",points),("patch",boxes)):
        prior = new["contrasts"]["V3/pinion"]["worst_step"][kind]
        require(rows and prior["delta"]==rows[0]["delta"],"kontrast tepesi")
    i,k = middle(w,1)[0]
    peak = dict(boxes[0],matrix=d[i,j[k]].reshape(5,5).tolist(),
                pixel_labels=[[list(labels)[c] for c in row] for row in ids[j[k]].reshape(5,5)],
                V3=int(patches[0][i,k]),shuttle=int(patches[1][i,k]),pinion=int(patches[2][i,k]))
    modified = [(int(xyz[l,0]),int(xyz[l,1]),int(i)+2,int(v[i,l]),int(s[i,l]),int(p[i,l]))
                for i,l in zip(*np.nonzero(s!=p),strict=True)]
    stats = dict(n=len(xyz),pixel=pixel,patch=patch,peak=peak,changed=modified,
                 age=agebins(d),patch_age=agebins(w),coverage=coverage(d,j,w),
                 regime=regime(d,j,w),grids=phase_stats(d,xyz,j,w),
                 direction=direction(a,b,d,basis),patch_direction=direction(a,b,w,grouped,j),
                 endpoint=attribution(d,basis,classification_from_terms(basis)),
                 patch_endpoint=attribution(w,grouped,classification_from_terms(grouped)),
                 composition=attribution(w,grouped,{"mixed":mixed,"one_label":~mixed}),
                 surface=attribution(d,basis,labels),
                 patch_surface=attribution(w,grouped,{k:m[j[:,12]] for k,m in labels.items()}),
                 colour_step=attribution(d,basis,dict(new=jump,other=~jump)))
    return stats,points,boxes,d[d>0],w[w>0]


def classification_from_terms(basis):
    left,right = basis[0]>0,basis[1]>0
    return dict(left=left&~right,right=right&~left,both=left&right,neither=~(left|right))


def pins():
    files = ("patchrisk32.py","gladesurface.py","wallreader.py","phaseveil.py","blind26.py",
             "lantern27.py","harbor28.py","harbor28fix.py","review31.py","review28.py")
    return {k:previous.sha(D/k) for k in files}


def verify(doc):
    require(doc["pin"]==PIN and doc["sources"]==pins(),"kaynak")
    require(doc["n"]==52 and doc["k"]==K,"koşul")
    records = []
    for group,count in zip(previous.GROUPS,previous.COUNTS,strict=True):
        rows = list(doc["groups"][group]["records"].values())
        require(len(rows)==count and fold(rows)==doc["groups"][group]["summary"],"grup toplamları")
        for row in rows:
            h = row["peak"]
            require(sum(map(sum,h["matrix"]))==h["delta"]==h["pinion"]-h["V3"]==row["patch"]["peak"],"harita")
            for name,key in (("endpoint","pixel"),("patch_endpoint","patch"),("surface","pixel"),
                             ("patch_surface","patch"),("colour_step","pixel"),("composition","patch")):
                s = aggregate(list(row[name].values()))
                require(sum(s["terms"])==s["harm"]==row[key]["harm"] and s["loss"]==row[key]["loss"],
                        "ayrışım")
            for kind,key in (("","pixel"),("patch_","patch")):
                part = row[kind+"direction"]
                for suffix,control in (("",row[key]),("_neither",row[kind+"endpoint"]["neither"])):
                    for metric in ("n","harm","loss"):
                        require(sum(part[k+suffix][metric] for k in ("angular","radial","tie"))==control[metric],
                                "uzunluk ve yön")
            require(sum(t["harm"]for t in row["grids"])==row["patch"]["harm"] and
                    sum(t["distributed_harm"]for t in row["grids"])==row["regime"]["distributed"]["harm"],
                    "ızgaralar")
        records.extend(rows)
    sums = fold(records)
    require(sums==doc["summary"],"özet")
    a,b = sums["pixel"],sums["patch"]
    require(a["n"]==613080*5 and a["peak"]==1415 and b["peak"]==4079 and a["loss"]==277186
            and a["gain"]==1320160 and a["vs_prior_lower"]==16 and a["vs_prior_higher"]==0,"kontroller")
    for k,r in (("pixel",0),("patch",2)):
        z = doc["overlap"][k]
        require(len(z["top"])==K and repeated(z["top"],r)==z,"örtüşme")


def collect(root):
    require(previous.sha(D/"evidence/pinion31_review.json")==PIN,"31. tur")
    review = previous.read("pinion31_review")
    def data(label):
        path = "evidence/"+label+".json"
        require(previous.sha(D/path)==review["sources"][path],label)
        return previous.read(label)
    ref = data("surface_orchard")
    groups,whole = {},[]
    points,boxes,dp,dw = [],[],[],[]
    for i,(group,(folder,label,suite),(oldfolder,prior)) in enumerate(
            zip(previous.GROUPS,RUNS,previous.BASE,strict=True)):
        new,old = data(label),data(prior)
        ninfo = new if i else data("pinion31stats")["capture"]
        oinfo = old if i else data("shuttle28stats")["capture"]
        table = {}
        for net in ("base","alt"):
            def stream(path,doc,info):
                return previous.get_stream(root,path,group,net,doc,info)
            files = [stream(folder,new,ninfo),stream(oldfolder,old,oinfo)]
            if i==0:
                files.append(stream("orchardsurface/tmpil6ayty9",ref,ref["capture"]))
            for batch in zip(*files,strict=True):
                tag = batch[0][0]
                require(all(t==tag for t,_ in batch) and tag not in table,"eşleme")
                curr,prior_data,ctrl = batch[0][1],batch[1][1],batch[-1][1]
                if i:
                    require(np.array_equal(curr["V3"],ctrl["V3"]),"V3 tekrarı")
                require(old["records"][tag]["sha"]["V3"]==new["records"][tag]["sha"]["V3"],"V3 özeti")
                pairs = dict(V3=ctrl["V3"],shuttle=prior_data["shuttle"],pinion=curr["pinion"])
                row,p,w,pa,wa = analyse(group,tag,suite,pairs,old["records"][tag],new["records"][tag],
                                          review["groups"][group]["records"][tag])
                points.extend(p)
                boxes.extend(w)
                dp.append(pa)
                dw.append(wa)
                table[tag] = row
        require(table.keys()==review["groups"][group]["records"].keys(),"kapsam")
        groups[group] = dict(records=table,summary=fold(list(table.values())))
        whole.extend(table.values())
        print(group,len(table),flush=True)
    return dict(pin=PIN,sources=pins(),n=len(whole),k=K,groups=groups,summary=fold(whole),
                distribution=dict(pixel=distribution(np.concatenate(dp)),patch=distribution(np.concatenate(dw))),
                overlap=dict(pixel=repeated(points,0),patch=repeated(boxes,2)))


def encode(doc):
    return (json.dumps(doc,separators=(",",":"),allow_nan=False)+"\n").encode()


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--record",action="store_true")
    args = parser.parse_args()
    doc = collect(args.root)
    verify(doc)
    buf = encode(doc)
    if args.record:
        with OUT.open("xb") as f:
            f.write(buf)
    require(OUT.read_bytes()==buf,"kayıt")
    print(sha256(buf).hexdigest())
