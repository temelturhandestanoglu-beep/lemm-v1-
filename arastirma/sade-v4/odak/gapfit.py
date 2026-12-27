"""Tek katkı gözlenirken yerleşik 3,00 çıkışını tahmin et. Yalnız faz 0."""
from pathlib import Path
import hashlib
import json
import os
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    for var in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
        os.environ[var] = "1"
    if hasattr(os,"sched_getaffinity"):
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})

import numpy as np
from PIL import Image, __version__ as pillow
import nullmodel as model

D = Path(__file__).resolve().parent
OUT = D/"evidence/gapfit.json"
COMMIT = "ffeb2d848aae3155ea30bd37735bfd457944aa6a"
STYLES = ("standard","natural","cinematic")
NAMES = ("helium","horizon")
SITES = [(i,j) for i in range(8) for j in range(16) if (2*i+j)%4 == 0]
PINS = {
    "nullmodel.py":"f4ce22b80915c12733de5bef3ce6e01888bbed299894b25620b846986dfd78c9",
    "nullplan.py":"a16454630d44a7a2a9df982601b00f886e1458527e2ca3a953d1d62e289c5cea",
    "evidence/sensitivity.json":"c3a5f088fdbba4c5cc0d52968471cb3f29c90c1f75b43e78c26f356edb21cc59",
    "bandbasis.py":"65bd020440e4d083f20b0949209f15932a2d72dbeb2c8074c09f65f9645d049d",
    "bandplan.py":"9b2ea04948c1e94439787cab941cbd22c65071e8fafb036de0257741f5308f1d",
    "bandmodel.py":"ab622f03e9f4cb5712a043373670f9a6085bb934fd7ae0faae618d468053bb96",
    "evidence/bandfit.json":"3f7d15bf2a49464a1a0c46d6ef25015c0bbd968d9cb87041654369dd49dd0316",
    "echomodel.py":"ffa088f3aca04f97a8e6f420b47f2e0008b7558df284e886e2d3f46778124c7e",
    "../koruma/pins.json":"19c83b4264ec1e6b7647f04cfc72491a30d761da69ab0f7ec846fc4f35cbd49f",
}
METHODS = ("light","repeat","linear","compact","linear_cv","compact_cv","oracle","repeat_raw")
SIZES = {"linear":2,"compact":8}
LIMIT = model.env["limit"]


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def sources():
    for path,h in PINS.items():
        assert digest(D/path)==h,path
    return {**PINS,**{k:digest(D/k) for k in ("gapfit.py","test_gapfit.py")}}


def read(folder,style):
    # Sadece X, P, Q panelleri. Bir geçişte X/P, iki geçişte X/Q.
    pins = json.loads((D/"../koruma/pins.json").read_text())
    panels = {}
    for n in (1,2):
        path = folder/f"witcher3_{style}_{n}pass.jpg"
        assert digest(path)==pins[path.name]
        with Image.open(path) as im:
            assert im.mode=="RGB" and im.size==(5760,1170)
            for k in (0,1):
                def box(i,j):
                    x,y = 1920*k+120*j+6,192+120*i+6
                    return x,y,x+108,y+108
                z = np.stack([np.asarray(im.crop(box(i,j))) for i,j in SITES])
                assert z.shape==(32,108,108,3)
                panels[n,k] = z.reshape(-1,3)/255.
    assert np.array_equal(panels[1,0],panels[2,0])
    return panels[1,0],panels[1,1],panels[2,1]


def observed(x,p,q,slot):
    if slot not in (0,1):
        raise ValueError("Faz 0 veya 1 olmalı")
    return p-x if slot==0 else q-p


def base(x,f):
    return np.clip(x+1.6*f,0.,1.)


def light(x,f):
    sh = 1.-model.env["smooth"](30./255.,60./255.,x.mean(-1,keepdims=True))
    return np.clip(.55*f,-14./255.,14./255.)+.30*f+9.5*sh*np.clip(f,-18./255.,18./255.)**2


def features(x,f,size):
    # Her çift RGB değeri ile kanalların ortak kaymasını ayrı ağırlıklandırır.
    yield f
    yield np.broadcast_to(f.mean(-1,keepdims=True),f.shape)
    if size==2:
        return
    assert size==8
    avg = x.mean(-1,keepdims=True)
    power = (f*f).sum(-1,keepdims=True)
    for z in (abs(f),f*(avg/(avg+32./255.)),f*(power/(power+36./255.**2))):
        yield z
        yield np.broadcast_to(z.mean(-1,keepdims=True),f.shape)


def step(x,f,weights):
    """[0,1] ölçeğinde X, tek işaretli katkı ve sabit katsayılar. Sınır öncesi artış."""
    return sum(w*v for w,v in zip(weights,features(x,f,len(weights)),strict=True))


def project(q,y):
    return q+LIMIT(q,y-q)


def settled(x,p,q):
    out = {name:[] for name in NAMES}
    for start in range(0,len(x),32768):
        s = slice(start,start+32768)
        values = model.pic(x[s],p[s],q[s],slot=0,gap=0.,past=None)
        for name in NAMES:
            out[name].append(values[name])
    return {name:np.concatenate(v) for name,v in out.items()}


def repeat(x,f):
    return settled(x,np.clip(x+f,0.,1.),np.clip(x+2.*f,0.,1.))


def moments(x,f,targets):
    q = base(x,f)
    z = [*features(x,f,8),*(LIMIT(q,targets[n]-q) for n in NAMES)]
    a = np.stack([v.ravel() for v in z],1)
    return (a.T@a)*(255.**2/len(a))


def solve(gram,size,name):
    h = gram[:size,:size]
    assert np.linalg.eigvalsh(h).min()>1.e-10
    w = np.linalg.solve(h,gram[:size,8+NAMES.index(name)])
    return (np.rint(w*8192.)/8192.).tolist()


def fit(blocks):
    assert set(blocks)==set(STYLES)
    out = {}
    for held in ("all",*STYLES):
        train = [blocks[s] for s in STYLES if s!=held]
        assert len(train)==(3 if held=="all" else 2)
        gram = np.mean(train,axis=0)
        out[held] = {n:{k:solve(gram,size,n) for k,size in SIZES.items()} for n in NAMES}
    return out


def byte(y):
    return np.rint(y.astype(np.float16).astype(np.float64)*255.)


def errors(y,t):
    assert y.shape==t.shape and 0.<=y.min() and y.max()<=1.
    d = (y-t)*255.
    c = d[:,(0,2)]-d[:,1:2]
    # Bölge başına eşit piksel var. RMS için kareler önce toplanır.
    def tile(v):
        return v.reshape(32,-1).mean(1)
    return np.stack([tile(abs(d)),tile(d*d),tile(c*c),tile(abs(byte(y)-byte(t)))],1)


def evaluate(x,f,targets,weights,style):
    q = base(x,f)
    shared = q+LIMIT(q,light(x,f))
    double = repeat(x,f)
    out = {}
    for name,t in targets.items():
        rows = dict(light=shared,repeat=project(q,double[name]))
        for split,suffix in (("all",""),(style,"_cv")):
            for k,w in weights[split][name].items():
                rows[k+suffix] = q+LIMIT(q,step(x,f,w))
        rows.update(oracle=project(q,t),repeat_raw=double[name])
        assert tuple(rows)==METHODS
        for k,y in rows.items():
            if k!="repeat_raw":
                assert np.all(abs(y-t)+1.e-12>=abs(rows["oracle"]-t))
        out[name] = {k:errors(y,t) for k,y in rows.items()}
    return out


def summarize(scores):
    ref = scores["light"][:,3]
    out = {}
    for k,z in scores.items():
        mae,mse,color,mae8 = z.mean(0)
        out[k] = dict(mae=mae,rmse=np.sqrt(mse),opponent=np.sqrt(color),mae8=mae8,
                      lower8=int((z[:,3]<ref).sum()),higher8=int((z[:,3]>ref).sum()),
                      max_tile_mae8=z[:,3].max())
    return out


def collect(groups):
    result = {}
    for n in NAMES:
        pooled = {k:np.concatenate([groups[s][n][k] for s in STYLES]) for k in METHODS}
        result[n] = dict(all=summarize(pooled),
                         styles={s:summarize(groups[s][n]) for s in STYLES},
                         tiles={k:v.tolist() for k,v in pooled.items()})
    return result


def verify(data):
    assert data["inputs"]==sources() and data["commit"]==COMMIT
    assert data["phase"]==0 and data["tiles"]==96 and data["pixels"]==1119744
    assert data["sites"]==[list(z) for z in SITES] and data["styles"]==list(STYLES)
    assert list(data["slots"])==["0","1"]
    for slot,g in data["slots"].items():
        assert g["observed"]==("P-X" if slot=="0" else "Q-P")
        assert fit({s:np.array(v) for s,v in g["grams"].items()})==g["weights"]
        for n in NAMES:
            result = g["results"][n]
            rows = {k:np.asarray(z) for k,z in result["tiles"].items()}
            assert tuple(rows)==METHODS
            for k,z in rows.items():
                assert z.shape==(96,4) and np.isfinite(z).all() and z.min()>=0.
                if k!="repeat_raw":
                    assert (z[:,:2]>=rows["oracle"][:,:2]-1.e-10).all()
            assert result["all"]==summarize(rows)
            for i,s in enumerate(STYLES):
                assert result["styles"][s]==summarize({k:z[32*i:32*(i+1)] for k,z in rows.items()})
            print(slot,n,"MAE8", {k:round(float(r["mae8"]),5) for k,r in result["all"].items()})


def run(folder):
    if not __debug__:
        raise RuntimeError("Denetimler açık olmalı")
    hashes = sources()
    db = {}
    for s in STYLES:
        x,p,q = read(folder,s)
        db[s] = (x,p,q,settled(x,p,q))
    slots = {}
    for slot in (0,1):
        blocks = {s:moments(x,observed(x,p,q,slot),t) for s,(x,p,q,t) in db.items()}
        weights = fit(blocks)
        groups = {s:evaluate(x,observed(x,p,q,slot),t,weights,s) for s,(x,p,q,t) in db.items()}
        slots[str(slot)] = dict(observed="P-X" if slot==0 else "Q-P",
                                grams={s:v.tolist() for s,v in blocks.items()},
                                weights=weights,results=collect(groups))
        print("Faz",slot,"tamamlandı",flush=True)
    return dict(inputs=hashes,commit=COMMIT,phase=0,styles=list(STYLES),tiles=96,
                sites=[list(z) for z in SITES],strength=3.,pixels=96*108**2,numpy=np.__version__,
                pillow=pillow,columns=["mae","mse","opponent_mse","mae8"],slots=slots)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Denetimler açık olmalı")
    if len(sys.argv)>1:
        doc = run(Path(sys.argv[1]))
        verify(doc)
        OUT.write_text(json.dumps(doc,allow_nan=False,ensure_ascii=False,separators=(",",":"))+"\n")
    else:
        verify(json.loads(OUT.read_text()))
