"""Cut 33, yalnız hazır kayıt üzerinde tam alan ve aynı konumlu V3 denetimi."""
import os
for _key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[_key] = "1"
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np
import cut33 as B

D = Path(__file__).resolve().parent
PIN = {"CUT33-PLAN.md":"34f0e7df46ed9d24c29faeb300007752249c816f1fe28ced8a6766c6ce0776b2",
       "cut33.py":"a4e3f22d4627bcd0c04624709efe8f86a9eddf1d12a835affc6baf34f240aab0"}
MARGIN = 5
MAIN = B.ARMS[:-1]
PAIRS = (("b","a"),("join","a"),("b","join"),("a","cold"),("b","cold"),("join","cold"))
TILES = ((0,1),(1,6),(6,16),*((q,q+16) for q in range(16,96,16)),(96,104),(104,128))
PERIODS = {**{f"{lo}-{hi-1}":(lo,hi) for lo,hi in TILES},
           "travel":(0,96),"stop":(96,128),"entry":(96,97),"still":(97,128),"all":(0,128)}
COLUMNS = ("red","green","blue","absolute","squared","opponent_abs","opponent_sq",
           "changed","over1","over2","step_sq","max_channel")
PEAK = ("x","y","method","V3","patch_x","patch_y","patch_method","patch_V3")
METRICS = ("trail","colour","step")


def require(ok,message):
    if not ok:
        raise ValueError(message)


def digest(a):
    return sha256(np.ascontiguousarray(a)).hexdigest()


def inner(a):
    return a[:,MARGIN:-MARGIN,MARGIN:-MARGIN]


def subtract(x,y):
    return np.subtract(x,y,dtype=np.int16)


def box(a,audit=False):
    """Bütün tam 5×5 toplamları. İkinci okumada bağımsız iki doğrudan toplam."""
    require(a.ndim==3 and min(a.shape[1:])>=5,"5×5 alan")
    h,w = a.shape[1]-4,a.shape[2]-4
    if audit:
        b = sum(a[:,i:i+h,:] for i in range(5))
        return sum(b[:,:,i:i+w] for i in range(5))
    # Eksen başına en büyük toplam 214 × 5 × 3 × 510² < 2³¹.
    b = np.cumsum(a,axis=1,dtype=np.int32)
    z = b[:,4:].copy()
    z[:,1:] -= b[:,:-5]
    b = np.cumsum(z,axis=2,dtype=np.int32)
    z = b[:,:,4:].copy()
    z[:,:,1:] -= b[:,:,:-5]
    return z


def hits(a,b,margin,relative):
    """En büyük a veya a−b. Eşitlikte küçük y, ardından küçük x."""
    z = a-b if relative else a
    if not len(z):
        return np.empty((0,4),np.int64)
    i = np.arange(len(z))
    y,x = np.unravel_index(z.reshape(len(z),-1).argmax(axis=1),z.shape[1:])
    return np.column_stack((x+margin,y+margin,a[i,y,x],b[i,y,x]))


def extremes(a,b,audit=False):
    require(a.shape==b.shape,"V3 alanı")
    x = box(a,audit)
    y = x if b is a else box(b,audit)
    return {name:np.column_stack((hits(a,b,MARGIN,rel),hits(x,y,MARGIN+2,rel))).tolist()
            for name,rel in (("peak",False),("delta",True))}


def fields(z,audit):
    """Temel hata ve renk, hesap sırasında int32, tüm alan toplamı int64."""
    v = z.astype(np.int32)
    if audit:
        r,g,b = np.moveaxis(v,-1,0)
        u,w = r-g,b-g
        m = np.maximum(np.maximum(abs(r),abs(g)),abs(b))
        return abs(r)+abs(g)+abs(b),r*r+g*g+b*b,abs(u)+abs(w),u*u+w*w,m
    o = v[...,::2]-v[...,1:2]
    return (abs(v).sum(-1,dtype=np.int32),np.einsum("...k,...k->...",v,v),
            abs(o).sum(-1,dtype=np.int32),np.einsum("...k,...k->...",o,o),abs(v).max(-1))


def sums(a):
    return a.sum(axis=(1,2),dtype=np.int64)


def step(z,start,end,audit):
    """Ön ek ve ortak bölüm hiçbir zaman aynı çağrıda yer almıyor."""
    first = max(1,start)
    a = z[first:end].astype(np.int32)-z[first-1:end-1]
    if audit:
        r,g,b = np.moveaxis(a,-1,0)
        return r*r+g*g+b*b
    return np.einsum("...k,...k->...",a,a)


def means(rows,area):
    n = len(rows)*area
    nt = sum(row[10] is not None for row in rows)*area
    totals = [sum(v for v in column if v is not None) for column in zip(*rows,strict=True)]
    totals[-1] = max(row[-1] for row in rows)
    f = dict(zip(COLUMNS,totals,strict=True))
    return dict(n=n,transitions=nt,**f,mae=f["absolute"]/(3*n),rms=math.sqrt(f["squared"]/(3*n)),
                chroma=math.sqrt(f["opponent_sq"]/(2*n)),
                temporal=math.sqrt(f["step_sq"]/(3*nt)) if nt else None)


def local_summary(local,rows,ref_totals,area,offset):
    out = {}
    for metric,col in zip(METRICS,(3,6,10),strict=True):
        section = out[metric] = {}
        for kind in ("peak","delta"):
            seq = local[metric][kind]
            hits_ = [(i,p) for i,p in enumerate(seq) if p is not None]
            if not hits_:
                section[kind] = None
                continue
            part = section[kind] = {}
            def value(a,b):
                return a-b if kind=="delta" else a
            for name,k in (("pixel",0),("patch",4)):
                i,p = max(hits_,key=lambda e:value(e[1][k+2],e[1][k+3]))
                x,y,a,b = p[k:k+4]
                part[name] = dict(frame=i+offset,x=x,y=y,method=a,V3=b,value=value(a,b))
            i,_ = max(hits_,key=lambda e:value(rows[e[0]][col],ref_totals[e[0]][METRICS.index(metric)]))
            a,b = rows[i][col],ref_totals[i][METRICS.index(metric)]
            part["frame"] = dict(frame=i+offset,method=a,V3=b,value=value(a,b),mean=value(a,b)/area)
    return out


def measure(z,ref,*,offset=0,cycle=False,audit=False):
    """İşaretli [T,H,W,RGB] farkları. Çevrim dizisi ayrıca ve kendi zamanında değerlendirilir."""
    require(z.shape==ref.shape and z.ndim==4 and z.shape[-1]==3 and
            z.dtype==ref.dtype==np.int16 and min(z.shape[1:3])>=5 and len(z)>0,"işaretli dizi")
    area = z.shape[1]*z.shape[2]
    rows,baseline = [],[]
    local = {key:{"peak":[],"delta":[]} for key in METRICS}
    for i in range(0,len(z),8):
        end = min(i+8,len(z))
        x = z[i:end]
        a,q,c,h,m = fields(x,audit)
        if ref is z:
            b,j = a,h
        else:
            b,_,_,j,_ = fields(ref[i:end],audit)
        u = step(z,i,end,audit)
        v = u if ref is z else step(ref,i,end,audit)
        # Bağımsız ilk karede zamansal karşılık yok. Her diğer adımın etiketi ikinci karedir.
        active = sums(u).tolist()
        quiet = sums(v).tolist()
        if not i:
            active.insert(0,None)
            quiet.insert(0,None)
        raw = np.column_stack((sums(x),sums(a),sums(q),sums(c),sums(h),sums(m>0),sums(m>1),sums(m>2)))
        for line,energy,peak in zip(raw.tolist(),active,m.max(axis=(1,2)).tolist(),strict=True):
            rows.append([*line,energy,peak])
        baseline.extend([*values] for values in zip(sums(b).tolist(),sums(j).tolist(),quiet,strict=True))
        for key,method,reference in (("trail",a,b),("colour",h,j),("step",u,v)):
            for name,data in extremes(method,reference,audit).items():
                if key=="step" and not i:
                    local[key][name].append(None)
                local[key][name].extend(data)
    if cycle:
        require(offset==16 and len(rows)==80,"çevrim")
        sections = {f"{lo}-{lo+15}":(lo-offset,lo-offset+16) for lo in range(16,96,16)}
    else:
        sections = PERIODS.copy() if len(rows)==128 else {}
    sections["all"] = (0,len(rows))
    periods = {k:means(rows[lo:hi],area) for k,(lo,hi) in sections.items()}
    if not cycle and len(rows)==128:
        for k in (*COLUMNS[:-1],"n","transitions"):
            full = periods["all"][k]
            require(full==periods["travel"][k]+periods["stop"][k] and
                    periods["stop"][k]==periods["entry"][k]+periods["still"][k] and
                    full==sum(periods[f"{a}-{b-1}"][k] for a,b in TILES),"aralıklar")
    for k,col,ix in zip(METRICS,(3,6,10),range(3),strict=True):
        local[k]["frame_mean"] = [None if row[col] is None else
            [row[col]/area,refrow[ix]/area,(row[col]-refrow[ix])/area]
            for row,refrow in zip(rows,baseline,strict=True)]
    result = dict(offset=offset,area=area,signed_sha256=digest(z.astype("<i2",copy=False)),
                  frames=rows,V3=baseline,local=local,periods=periods,
                  worst=local_summary(local,rows,baseline,area,offset))
    if cycle:
        result["phases"] = [means(rows[q::16],area) for q in range(16)]
    return result


def mask(a):
    return dict(n=int(a.sum()),bits=np.packbits(a,bitorder="little").tobytes().hex())


def decay(z):
    """Ana fark son duruşta sönüyor mu? İlk sönmeden ve ilk farktan sonraki dönüşler."""
    active = (z!=0).any(-1)
    require(len(z)==128,"ortak süre")
    a = active[96:]
    seen = np.logical_or.accumulate(a,axis=0)
    again = seen[:-1]&~a[:-1]&a[1:]
    all_seen = np.logical_or.accumulate(active,axis=0)
    after = all_seen[95:-1]&~active[95:-1]&active[96:]
    def last(v,offset):
        t = np.flatnonzero(v.any((1,2)))
        return offset+int(t[-1]) if len(t) else None
    last_pos = np.where(a,np.arange(1,33)[:,None,None],0).max(0)
    histogram = np.bincount(last_pos.ravel(),minlength=33)
    return dict(last=last(active,0),stop_last=last(a,96),never_in_stop=mask(~a.any(0)),
                never_extinguished=mask(a.all(0)),returns_in_stop=mask(again.any(0)),
                returns_including_travel=mask(after.any(0)),returns_per_frame=after.sum((1,2)).tolist(),
                stop_first_nonzero_after_zero=mask(((~np.logical_and.accumulate(a,axis=0))&a).any(0)),
                stop_last_histogram=histogram[1:].tolist())


def colour_jumps(a,b):
    def level(z):
        r,g,u = np.moveaxis(z.astype(np.int16),-1,0)
        return np.maximum(abs(np.diff(r-g,axis=0)),abs(np.diff(u-g,axis=0)))
    stable = level(b)==0
    hits_ = stable & (level(a)>1)
    frames = [None]+np.column_stack((sums(stable),sums(hits_))).tolist()
    parts = PERIODS if len(a)==128 else {"all":(0,len(a))}
    return dict(frames=frames,periods={key:dict(stable=int(stable[max(0,l-1):h-1].sum()),
                      added=int(hits_[max(0,l-1):h-1].sum())) for key,(l,h) in parts.items()})


def cycles(a,first):
    pre = np.arange(16,96)%16 if first else np.arange(80)
    return subtract(a[16:96],a[pre])


def compare_method(arms,v3,game,audit=False):
    """Kollara göre karşılaştırmaları ayrı sakla. A′ tam kontrolü başta yapılmıştır."""
    post = {k:inner(arms[k])[B.offset(k):] for k in MAIN}
    control = post if arms is v3 else {k:inner(v3[k])[B.offset(k):] for k in MAIN}
    a,b,j = (post[k] for k in ("a","b","join"))
    require(np.array_equal(subtract(b,a),subtract(b,j)+subtract(j,a)),"B−A ayrışımı")
    def scores(x,y):
        return measure(x,x if post is control else y(),audit=audit)
    pairs = {}
    for x,y in PAIRS:
        z = subtract(post[x],post[y])
        data = scores(z,lambda:subtract(control[x],control[y]))
        if (x,y)==("b","a"):
            data["decay"] = decay(z)
        pairs[x+"-"+y] = data
    effects,jumps,loops = {},{},{}
    for k in MAIN:
        x,y = post[k],control[k]
        g = inner(game[k])
        n = B.offset(k)
        effects[k] = dict(common=scores(subtract(x,g[n:]),lambda:subtract(y,g[n:])))
        jumps[k] = dict(common=colour_jumps(x,y))
        if n:
            p,q = inner(arms[k][:n]),inner(v3[k][:n])
            effects[k]["prefix"] = scores(subtract(p,g[:n]),lambda:subtract(q,g[:n]))
            jumps[k]["prefix"] = colour_jumps(p,q)
        loops[k] = {}
        for label,first in (("previous",False),("first",True)):
            z = cycles(x,first)
            r = z if control is post else cycles(y,first)
            loops[k][label] = measure(z,r,offset=16,cycle=True,audit=audit)
    return dict(pairs=pairs,effect=effects,new_colour=jumps,cycles=loops,
                repeat_a=dict(identical="a",frames=160,changed=0))


def game_pixels(inputs):
    """Yalnız doğrulanmış tam ölçümde. Tekrarlı girişler her seferinde kayda göre denetlenir."""
    B.check_matches(inputs)
    cache,game = {},{}
    for arm in B.ARMS:
        block = []
        for i,pins in enumerate(inputs[arm]):
            key = B.key(arm,i)
            if key not in cache:
                planes = B.planes(arm,i)
                cache[key] = ([digest(z) for z in planes],planes[0][...,:3])
            check,rgb = cache[key]
            require(list(pins)==check,f"{arm} {i} oyun girişi")
            block.append(rgb)
        game[arm] = np.stack(block)
    return game


def verify_method(arms,game,hashes,label):
    require(tuple(arms)==tuple(game)==B.ARMS and set(hashes)==set(B.ARMS),"kol kapsamı")
    for k,a in arms.items():
        require(a.dtype==np.uint8 and a.shape==game[k].shape and
                a.shape[0]==B.offset(k)+B.POST and a.shape[-1]==3 and digest(a)==hashes[k],
                label+"/"+k+" ham çıktı")
    a,r = arms["a"],arms["repeat_a"]
    if not np.array_equal(a,r):
        i,y,x,c = (int(t) for t in np.unravel_index(np.argmax(a!=r),a.shape))
        raise ValueError(f"{label} A ve A′ ayrıştı t={i}, x={x}, y={y}, c={c}, {a[i,y,x]} ve {r[i,y,x]}")


def network(iterator,net,names,game,files,audit):
    out = {}
    for expected,(name,arms) in zip(names,iterator,strict=True):
        require(name==expected,"yöntem sırası")
        verify_method(arms,game,files["arms"][name],net+"/"+name)
        if name=="V3":
            base = arms
        out[name] = compare_method(arms,base,game,audit)
    return out


def sources():
    keys = (*PIN,"cutscore34.py","test_cutscore34.py","cutrun34.py")
    files = {k:sha256((D/k).read_bytes()).hexdigest() for k in keys}
    require(all(files[k]==pin for k,pin in PIN.items()),"ön kayıt değişti")
    return files


def score(root,prepared_pin,record_pin,*,audit=False):
    """Koşucu ilk kaydı ve A′ dâhil çağrı izlerini doğrulamadan blok açılmaz."""
    import cutrun34 as run
    root = Path(root)
    verified = run.verify_capture(root,prepared_pin)
    require(verified==record_pin==run.digest(root/"record.json"),"ilk kayıt")
    cap = run.read(root/"record.json")
    files = sources()
    methods = cap["methods"]
    names = [m["name"] for m in methods]
    require(cap["strength"]==3. and cap["version"]==3,"güç ve sürüm")
    require(cap["prepared_sha256"]==prepared_pin and
            all(cap["sources"].get(k)==h for k,h in files.items()),"hazırlık ve puanlayıcı kimliği")
    require(cap["frames_per_method"]==768 and cap["calls_per_method"]==773 and
            cap["frames"]==1536*len(names) and cap["calls"]==1546*len(names),"kare ve çağrı sayısı")
    require(len(names)>=2 and names[0]=="V3" and len(set(names))==len(names) and
            cap["candidate"] in names[1:] and tuple(run.NETS)==("base","alt") and
            set(cap["files"])==set(run.NETS),"yöntem veya ağ listesi")
    game = game_pixels(cap["inputs"])
    records = {}
    for net in run.NETS:
        path = root/(net+".bin")
        info = cap["files"][net]
        require(path.stat().st_size==len(names)*66060288 and run.digest(path)==info["trace"],
                net+" ham dosya")
        records[net] = network(run.blocks(path,names),net,names,game,info,audit)
        require(run.digest(path)==info["trace"],"ölçüm sırasında ham kayıt değişti")
    require(run.digest(root/"record.json")==verified and files==sources(),"kayıt veya kaynak değişti")
    return dict(scope="Cut 33",strength=3.,version=3,candidate=cap["candidate"],names=names,methods=methods,
                area=[B.W-10,B.H-10],computations_per_method_and_net=dict(frames=768,calls=773),
                columns=list(COLUMNS),peak_columns=list(PEAK),V3_columns=list(METRICS),
                frame_mean_columns=["method","V3","delta"],
                sources=files,prepared_sha256=prepared_pin,record_sha256=record_pin,
                inputs_sha256=cap["input_sha256"],files=cap["files"],records=records)


def encode(doc):
    return (json.dumps(doc,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n").encode()


def main():
    if not __debug__:
        raise RuntimeError("Python -O kapatılmalı")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--prepared-sha",required=True)
    parser.add_argument("--record-sha",required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--draft",type=Path)
    mode.add_argument("--verify",type=Path)
    a = parser.parse_args()
    doc = score(a.root,a.prepared_sha,a.record_sha,audit=a.verify is not None)
    raw = encode(doc)
    if a.draft:
        with a.draft.open("xb") as stream:
            stream.write(raw)
    else:
        require(a.verify.read_bytes()==raw,"bağımsız tam puan uyuşmazlığı")
    print("taslak" if a.draft else "doğrulandı",sha256(raw).hexdigest())


if __name__=="__main__":
    main()
