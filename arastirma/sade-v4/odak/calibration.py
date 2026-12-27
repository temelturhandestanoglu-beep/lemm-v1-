"""Faz 0'da ölçülen renk artışları ve stil dışlama denetimi."""
from pathlib import Path
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True
for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[var] = "1"
if hasattr(os, "sched_getaffinity"):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
import numpy as np
from PIL import Image, __version__ as pillow
from transportfit import forward

D = Path(__file__).resolve().parent
SITES = [(i,j) for i in range(8) for j in range(16) if (2*i+j)%4 == 0]
STYLES = ("standard","natural","cinematic")
OPTIONS = ("b","mean","axial")
LABELS = {
    "constant": ["all"],
    "cos": ["undefined","[-1,0]","(0,.8)","[.8,1]"],
    "bend": ["[0,.25)","[.25,.5)","[.5,1]"],
    "norm_b": ["0","(0,2]","(2,8]",">8"],
    "light": ["<26.775","[26.775,72)",">=72"],
    "sat": ["[0,.25)","[.25,.5)","[.5,1]"],
}
SIZES = {k:len(v) for k,v in LABELS.items()}
SIZES["joint"] = int(np.prod(list(SIZES.values())))
PINS = {"transportfit.py":"cb548718a3a7005cbdc7b04d0557903e537a94918ff6f26ffd9dd0495e5aa1c3",
        "flowmodel.py":"302cbe51eec41dd90320106c81a4274c013fc74ace295cdd288d508f519c7093",
        "../koruma/pins.json":"19c83b4264ec1e6b7647f04cfc72491a30d761da69ab0f7ec846fc4f35cbd49f"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    assert all(digest(D/f) == h for f,h in PINS.items())
    return dict(PINS, **{"calibration.py":digest(Path(__file__))})


def read(folder,style,pins):
    panels = {}
    for step,columns in enumerate(((0,1,2),(0,1),(0,2)),1):
        path = folder/f"witcher3_{style}_{step}pass.jpg"
        assert digest(path) == pins[path.name]
        with Image.open(path) as im:
            assert im.mode == "RGB" and im.size == (5760,1170)
            for k in columns:
                def box(i,j):
                    x,y = k*1920+120*j+6, 192+120*i+6
                    return x,y,x+108,y+108
                pixels = np.stack([np.asarray(im.crop(box(i,j))) for i,j in SITES])
                assert pixels.shape == (32,108,108,3)
                panels[step,k] = pixels.reshape(-1,3).astype(np.float64)
    x = panels[1,0]
    assert np.array_equal(x,panels[2,0]) and np.array_equal(x,panels[3,0])
    return x,panels[1,1],panels[2,1],panels[1,2],panels[3,2]


def dot(a,b):
    return (a*b).sum(1)


def strata(x,a,b):
    na,nb = np.sqrt(dot(a,a)),np.sqrt(dot(b,b))
    cos = dot(a,b)/np.maximum(1.,na*nb)
    bend = np.sqrt(dot(a-b,a-b))/np.maximum(1.,na+nb)
    sat = np.ptp(x,axis=1)/np.maximum(1.,x.max(1))
    g = dict(constant=np.zeros(len(x),int),
             cos=np.select([na*nb==0,cos<=0,cos<.8],[0,1,2],3),
             bend=np.digitize(bend,[.25,.5]),
             norm_b=np.digitize(nb,[0.,2.,8.],right=True),
             light=np.digitize(x@np.array([.25,.5,.25]),[.105*255,72]),
             sat=np.digitize(sat,[.25,.5]))
    g["joint"] = np.ravel_multi_index(tuple(g.values()),tuple(map(len,LABELS.values())))
    return g


def measure(x,p,q,n1,n3):
    a,b = p-x,q-p
    axial = b*(1+np.clip(dot(a,b-a)/(dot(a,a)+4.),-.5,.5))[:,None]
    np.testing.assert_allclose(axial,255*forward(a/255,b/255)["axial"],rtol=0,atol=1e-12)
    groups = strata(x,a,b)
    data = {}
    for name,t in {"N1-X":n1-x,"N1-Q":n1-q,"N3-Q":n3-q}.items():
        columns = [np.ones(len(x))]
        for v in (b,.5*(a+b),axial,a):
            e = v-t
            rg,bg = e[:,0]-e[:,1],e[:,2]-e[:,1]
            # Eksensel vektör b'nin pozitif katı. Tam diklikte işareti koru.
            u = b if v is axial else v
            columns += [dot(e,e)/3, (rg*rg+bg*bg)/2,
                        (dot(u,u)>0)&(dot(t,t)>0), dot(u,t)<0]
        data[name] = {}
        for k,g in groups.items():
            rows = np.array([np.bincount(g,weights=z,minlength=SIZES[k]) for z in columns]).T
            np.testing.assert_allclose(rows.sum(0),[z.sum() for z in columns],rtol=1e-10)
            data[name][k] = rows
    return data


def scores(row):
    n = int(row[0])
    out = {"pixels":n}
    if n:
        costs = row[1:].reshape(4,4)
        out["best"] = OPTIONS[costs[:3,0].argmin()]
        for key,(rgb,clr,valid,opposite) in zip((*OPTIONS,"a"),costs,strict=True):
            out[key] = dict(rgb=np.sqrt(rgb/n),color=np.sqrt(clr/n),
                            defined=int(valid),opposite=int(opposite))
    return out


def transfer(train,test,n1,n3):
    # Seçimde yalnız iki eğitim stilinin RGB hata kareleri kullanılır.
    cost = train[:,1::4][:,:3]
    choice = cost.argmin(1)
    empty = train[:,0]==0
    choice[empty] = cost.sum(0).argmin()
    rgb,color = test[:,1::4][:,:3],test[:,2::4][:,:3]
    index = np.arange(len(test)),choice
    n = test[:,0]
    best = rgb.min(1)
    assert n.sum() == 32*108**2 and train[:,0].sum() == n.sum()*2
    assert np.all(rgb[index] >= best)
    def final(ref):
        assert np.array_equal(n,ref[:,0])
        return np.sqrt(ref[:,1::4][:,:3][index].sum()/n.sum())
    return dict(rgb=np.sqrt(rgb[index].sum()/n.sum()),color=np.sqrt(color[index].sum()/n.sum()),
                final_N1=final(n1),final_N3=final(n3),
                held_bin_min_rgb=np.sqrt(best.sum()/n.sum()),
                nonoptimal_pixels=int(n[rgb[index]>best+1e-9].sum()),
                fallback_pixels=int(n[empty].sum()),
                selected_pixels={key:int(n[choice==i].sum()) for i,key in enumerate(OPTIONS)})


def run(folder):
    hashes = sources()
    pins = json.loads((D/"../koruma/pins.json").read_text())
    stats = {s:measure(*read(folder,s,pins)) for s in STYLES}
    results = {}
    for target in stats[STYLES[0]]:
        pooled = {k:sum(stats[s][target][k] for s in STYLES) for k in SIZES}
        totals = {s:stats[s][target] for s in STYLES}
        totals["all"] = pooled
        groups = {s:{k:dict(zip(labels,map(scores,t[k]),strict=True))
                     for k,labels in LABELS.items()} for s,t in totals.items()}
        cv = {}
        for held in STYLES:
            cv[held] = {}
            for k in SIZES:
                train = sum(stats[s][target][k] for s in STYLES if s!=held)
                t = stats[held]
                cv[held][k] = transfer(train,t[target][k],t["N1-Q"][k],t["N3-Q"][k])
                if target.endswith("-Q"):
                    assert cv[held][k]["rgb"] == cv[held][k]["final_"+target[:2]]
                if k=="constant":
                    row = groups[held][k]["all"]
                    choice = max(OPTIONS,key=cv[held][k]["selected_pixels"].get)
                    assert row[choice]["rgb"] == cv[held][k]["rgb"]
        cv["pooled"] = {k:{m:np.sqrt(np.mean([cv[s][k][m]**2 for s in STYLES]))
                           for m in ("rgb","color","held_bin_min_rgb","final_N1","final_N3")} for k in SIZES}
        results[target] = dict(groups=groups,cv=cv)
    assert sources() == hashes and len(SITES)*3==96
    report = dict(sources=hashes,numpy=np.__version__,pillow=pillow,phase=0,
                  sites_per_style=SITES,pixels=96*108**2,choices=OPTIONS,targets=results)
    text = json.dumps(report,indent=2,allow_nan=False)+"\n"
    (D/"evidence/calibration.json").write_text(text)
    for k,v in results.items():
        print(k,{g:round(float(r["rgb"]),5) for g,r in v["cv"]["pooled"].items()})


if __name__ == "__main__":
    run(Path(sys.argv[1]))
