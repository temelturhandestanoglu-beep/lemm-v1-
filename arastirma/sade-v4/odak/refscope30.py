"""Sabit JPEG panellerinin ortak hedef konumuna duyarlılığı. Model çalıştırmaz."""
import os
for name in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
import argparse
import hashlib
from itertools import product
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, JpegImagePlugin, __version__ as PIL_VERSION

D = Path(__file__).resolve().parent
OUT = D/"evidence/refscope30.json"
PINS = D/"../koruma/pins.json"
PIN = "19c83b4264ec1e6b7647f04cfc72491a30d761da69ab0f7ec846fc4f35cbd49f"
STYLES = ("standard","natural","cinematic")
TARGETS = ("N1","N3")
FIELDS = ("rgb","light","detail","colour")
NODES = tuple(product((-1,0,1),repeat=2))  # dx,dy
RADII = {"quarter":4,"half":2}
IDS = [i for i in range(128) if (2*(i//16)+i%16)%4!=0]
LIGHT = np.array([1,2,1],np.int32)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(data):
    return (json.dumps(data,separators=(",",":"),allow_nan=False)+"\n").encode()


def crop(panel):
    require(panel.shape==(978,1920,3) and panel.dtype==np.uint8,"panel boyutu")
    rows = panel[:960].reshape(8,120,16,120,3).swapaxes(1,2)
    return np.ascontiguousarray(rows[np.array(IDS)//16,np.array(IDS)%16,5:115,5:115])


def load(data,style,pins):
    images,meta = {},{}
    for passno in (1,2,3):
        name = f"witcher3_{style}_{passno}pass.jpg"
        path = data/name
        require(sha(path.read_bytes())==pins[name],name)
        with Image.open(path) as im:
            require(im.mode=="RGB" and im.size==(5760,1170),"JPEG boyutu")
            meta[name] = {"sha256":pins[name],"sampling":JpegImagePlugin.get_sampling(im),
                          "quantization_sha256":sha(encode(im.quantization))}
            x,amd,nv = np.split(np.asarray(im)[192:],3,axis=1)
            digest = sha(x.tobytes())
            if passno==1:
                original = digest
                images["X"] = crop(x)
            require(digest==original,"aynı stil içinde X değişti")
            if passno in (2,3):
                images["A"+str(passno)] = crop(amd)
            if passno in (1,3):
                images["N"+str(passno)] = crop(nv)
    return images,meta,original


def window(z,dx=0,dy=0):
    h,w = z.shape[1:3]
    return z[:,1+dy:h-1+dy,1+dx:w-1+dx]


def transform(z,metric):
    if metric=="rgb":
        return z
    if metric=="colour":
        return np.stack((z[...,0]-z[...,1],z[...,2]-z[...,1]),axis=-1)
    y = z@LIGHT
    if metric=="light":
        return y
    if metric=="detail":
        return np.concatenate([np.diff(y,axis=k).reshape(len(y),-1) for k in (1,2)],axis=1)
    raise ValueError(metric)


def adjoint_product(z,metric):
    """LᵀLz, parlaklık işlemlerinde ölçek sonradan paydada uygulanır."""
    if metric=="rgb":
        return z
    if metric=="colour":
        r,b = z[...,0]-z[...,1],z[...,2]-z[...,1]
        return np.stack((r,-r-b,b),axis=-1)
    y = z@LIGHT
    if metric=="detail":
        t = np.zeros_like(y)
        dx,dy = np.diff(y,axis=2),np.diff(y,axis=1)
        t[:,:,:-1] -= dx
        t[:,:,1:] += dx
        t[:,:-1,:] -= dy
        t[:,1:,:] += dy
        y = t
    else:
        require(metric=="light","ölçü")
    return y[...,None]*LIGHT


def per_tile(z):
    return z.reshape(len(z),-1).sum(1,dtype=np.int64)


def scores(a2,a3,t,metric):
    """A2 ve A3 kırpılmış, t bir piksel çerçeveli. Tüm paylar tamsayı."""
    require(t.shape==(len(a2),a2.shape[1]+2,a2.shape[2]+2,3) and a2.shape==a3.shape,"halo")
    for v in (a2,a3,t):
        require(v.dtype==np.int32 and v.min()>=0 and v.max()<=255,"RGB8 giriş")
    u,v,h = [transform(x,metric) for x in (a2,a3,window(t))]
    scale = 16 if metric in ("light","detail") else 1
    denominator = u[0].size*scale
    e2,e3 = per_tile((u-h)**2),per_tile((v-h)**2)
    constant = per_tile(v*v-u*u)
    dual = adjoint_product(a3-a2,metric)
    columns = [constant-2*per_tile(dual*window(t,dx,dy)) for dx,dy in NODES]
    gap = np.stack(columns,axis=1)
    require(np.array_equal(gap[:,4],e3-e2),"sıfır kayma")
    return dict(den=denominator,second=e2.tolist(),third=e3.tolist(),
                nodes=gap.tolist(),rounding=per_tile(np.abs(dual)).tolist())


def knots(x,d):
    """Sabit konumlardaki paylardan ±1/d kutusunun dokuz düğümüne geç."""
    require(type(d) is int and d in RADII.values(),"yarıçap")
    u = np.asarray(x,dtype=np.int64).reshape(-1,3,3)
    z = (d-1)**2*u[:,1:2,1:2]+(d-1)*(u[:,:,1:2]+u[:,1:2,:])+u
    return z.reshape(-1,9)


def band(v,d,den):
    lo,hi = int(v.argmin()),int(v.argmax())
    def point(i):
        return dict(dx=NODES[i][0]/d,dy=NODES[i][1]/d,gap=float(v[i]/den))
    return dict(min=point(lo),max=point(hi))


def counts(rows,ids,d):
    k = knots(rows["nodes"],d)
    den = rows["den"]*d*d
    margin = np.array(rows["rounding"],dtype=np.int64)*d*d
    best,worst,center = k.min(1),k.max(1),k[:,4]
    third,second = worst<0,best>0
    both = (best<0)&(worst>0)
    s = k.sum(0)
    require(len(ids)==len(k),"kimlik")
    fields = dict(always_A3=third,always_A2=second,reversible=both,
                  tie_possible_only=~(third|second|both),A3_to_A2=(center<0)&(worst>0),
                  A2_to_A3=(center>0)&(best<0),zero_to_either=(center==0)&both,
                  rounded_cert_A3=worst+margin<0,rounded_cert_A2=best-margin>0)
    require(sum(int(mask.sum()) for mask in list(fields.values())[:4])==len(ids),"işaret")
    m = margin.sum()
    return dict(**{k:int(mask.sum()) for k,mask in fields.items()},
                changed_ids=[tag for tag,on in zip(ids,both,strict=True) if on],
                common=band(s,d,den*len(k)),
                common_rounding_outer=[float((s.min()-m)/(den*len(k))),float((s.max()+m)/(den*len(k)))],
                independent=[float(best.sum()/(den*len(k))),float(worst.sum()/(den*len(k)))])


def summary(rows,ids):
    n = len(ids)
    v = np.asarray(rows["nodes"],dtype=np.int64)[:,4]
    d = rows["den"]
    delta = np.array(rows["third"])-np.array(rows["second"])
    require(np.array_equal(v,delta) and len(v)==n,"ortak adres")
    return dict(n=n,rms_A2=math.sqrt(sum(rows["second"])/(d*n)),rms_A3=math.sqrt(sum(rows["third"])/(d*n)),
                gap=float(v.sum()/(d*n)),A2=int((v>0).sum()),A3=int((v<0).sum()),ties=int((v==0).sum()),
                **{label:counts(rows,ids,r) for label,r in RADII.items()})


def combine(items):
    d = items[0]["den"]
    require(all(t["den"]==d for t in items),"ortak payda")
    return dict(den=d,**{k:[v for row in items for v in row[k]] for k in ("second","third","nodes","rounding")})


def aggregate(groups):
    ids = [s+"/"+str(i) for s in STYLES for i in IDS]
    result,styles = {},{}
    for target in TARGETS:
        result[target] = {}
        for metric in FIELDS:
            items = [groups[s][target][metric] for s in STYLES]
            for style,item in zip(STYLES,items,strict=True):
                styles.setdefault(style,{}).setdefault(target,{})[metric] = summary(item,IDS)
            row = result[target][metric] = summary(combine(items),ids)
            # Aynı konumda, aynı hedef sırasındaki farklı stil etkisi.
            choices = np.asarray([u["nodes"] for u in items],dtype=np.int64)[:,:,4]
            row["across_styles"] = dict(A2_all=int(np.all(choices>0,0).sum()),
                                         A3_all=int(np.all(choices<0,0).sum()),
                                         opposite=int(((choices.min(0)<0)&(choices.max(0)>0)).sum()))
    return result,styles


def signal(images):
    result = {}
    for k,z in images.items():
        data = {}
        for metric in FIELDS:
            u = transform(window(z).astype(np.int32),metric)
            scale = 4 if metric in ("light","detail") else 1
            data[metric] = float(math.sqrt(np.mean(u*u))/scale)
        result[k] = data
    return result


def run(data):
    require(sha(PINS.read_bytes())==PIN,"JPEG listesi")
    pins = json.loads(PINS.read_text())
    groups,signals,originals,meta = {},{},{},{}
    for style in STYLES:
        images,info,originals[style] = load(data,style,pins)
        meta.update(info)
        signals[style] = signal(images)
        a,b = (window(images[n]).astype(np.int32) for n in ("A2","A3"))
        targets = groups[style] = {}
        for label in TARGETS:
            t = images[label].astype(np.int32)
            targets[label] = {k:scores(a,b,t,k) for k in FIELDS}
        print(style,flush=True)
    overall,styles = aggregate(groups)
    return dict(scope="recorded JPEG panels",ids=IDS,nodes=NODES,radii=RADII,
                source=sha(Path(__file__).read_bytes()),pins=PIN,files=meta,originals=originals,
                numpy=np.__version__,pillow=PIL_VERSION,signals=signals,
                overall=overall,styles=styles,raw=groups)


if __name__=="__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder",type=Path)
    args.add_argument("--record",action="store_true")
    cfg = args.parse_args()
    doc = encode(run(cfg.folder))
    if cfg.record:
        with OUT.open("xb") as f:
            f.write(doc)
    require(OUT.read_bytes()==doc,"kanıt değişti")
    print(sha(doc))
