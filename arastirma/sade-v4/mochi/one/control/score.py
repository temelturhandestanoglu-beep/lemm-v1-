"""1,00 şerit kayıtları. V3 ve Chime'ın gerçek tek geçişten uzaklığı. Yalnız okuma."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

if __package__:
    from . import direct as d
else:
    import direct as d

b, check, sha = d.b, d.check, d.sha
SEAM = "48175ecfc9c14ae37eae8c4d7381905b7e45b2d4371d198fd62a9c1ecaae2725"
MATCHED = "b346c51396e693b9f98f34db5a7350de73e959648858bf38d74596364a5c555d"
LAUNCHER = "68cbe352ef834f10902522f71eb6311f7787bebc78939614ea42c86333d32b19"
PINS = {"small":"7ca7f9bdfb7ab0e9b95338ff23b5e0e48b6d84eec4fc967a3075bf7bd4fcc572",
        "silver":"74409b946fe897183dc52718e33d3189766f297c41baa7ba85f5fb293c4d821c"}
s = b.helper("one/seam.py", SEAM)
METHODS = ("v3","chime")
SIGNALS = ("direct",*METHODS)


def controls(model):
    check(sha(b.MOCHI/"matched.py") == MATCHED, "matched.py changed")
    controls_file = s.REAL/f"{model}-1-v3-chime-event.json"
    pics, proof, doc = s.recordings(b.LAB, model, controls_file, PINS[model])
    check(set(doc["methods"]) == set(METHODS), "unexpected comparison")
    steps = d.MODELS[model][1]+1
    for entry in doc["methods"].values():
        for r in entry["records"]:
            check([row[:4] for row in r["measurements"]] ==
                  [[t,1+int(t==0),steps*(1+int(t==0)),t] for t in range(8)], "control history")
    return pics,proof,doc


def captures(model,trials):
    check(len(trials)==2 and len(set(trials))==2, "two distinct trials required")
    check(sha(Path(d.__file__))==LAUNCHER, "unexpected direct verifier")
    direct = [d.run(model,"stripe",key,launch=False) for key in trials]
    d.compare(*direct)
    targets = []
    for key,rec in zip(trials,direct):
        folder = d.destination(model,"stripe",key)
        path = folder/"colour.rgba"
        check(path == Path(rec["argv"][-1]) and rec["method"]=="direct" and rec["strength"]==1
              and rec["scene"]=="stripe" and rec["model"]==model, "wrong direct recording")
        raw = np.memmap(path,mode="r",dtype=np.uint8,shape=(8,320,320,4))
        check([sha256(p).hexdigest() for p in raw]==rec["frame_sha256"] and
              sha(path)==rec["rgba_sha256"],"direct frames changed")
        targets.append(raw)
    check(np.array_equal(*targets), "different direct RGBA")
    (v,c),ident,doc = controls(model)
    ref = direct[0]
    for method in METHODS:
        row = doc["methods"][method]["records"][0]
        check(all(ref[k]==row[k] for k in ("model","strength","scene","frames","size","driver","env","columns"))
              and row["files"][d.assets.MODELS[model][0]]==ref["files"][d.assets.MODELS[model][0]],
              "different model, weights, driver or scene")
    for t in range(8):
        rgba,mv = d.planes("stripe",t)
        check(np.array_equal(rgba[...,:3],s.source(t)[0]) and
              [sha256(p).hexdigest() for p in (rgba,mv)]==ref["reconstructed_rgba_mv_sha256"][t],
              "source reconstruction")
    ident["direct"] = dict(build=d.BUILD,launcher=LAUNCHER,files=ref["files"],
                           private_assets=ref["private_assets_sha256"],frames=ref["frame_sha256"],
                           rgba=ref["rgba_sha256"],measurements=ref["measurements"],
                           trials={key:sha(d.destination(model,"stripe",key)/"record.json") for key in trials})
    return (targets[0][...,:3],v,c),ident,doc


def phase(t):
    # Slot follows the pinned two-slot stage. Its initial frame invokes both slots.
    return "reset" if t==0 else "slot"+str(t%2)


def add(row,key,n):
    row[key] = row.get(key,0) + int(n)


def norm(a):
    return np.einsum("ij,ij->i",a,a)


def track(out,key,diff,addresses,axis,t):
    i = int(diff.argmax())
    delta = int(diff[i])
    if delta > (out.get(key) or {}).get("sse",0):
        out[key] = dict(t=t,axis=axis,x=int(addresses[1][i]),y=int(addresses[0][i]),sse=delta)
    else:
        out.setdefault(key,None)


def extend(out,pics,addresses,axis,t,temporal):
    """Vectors are selected RGB or opponent samples X, D, V, C in signed code units."""
    x,target,v,c = pics
    n = len(x)
    if n == 0:
        return
    add(out,"n",n)
    add(out,"components",x.size)
    ref = target-x
    power = norm(ref)
    add(out,"direct_effect_sse",power.sum())
    add(out,"direct_active",(power>0).sum())
    add(out,"direct_signal_sse",norm(target).sum())
    add(out,"source_signal_sse",norm(x).sum())
    errors = []
    for key,signal in zip(METHODS,(v,c)):
        m = out.setdefault(key,{})
        e = signal-target
        effect = signal-x
        dot = np.einsum("ij,ij->i",effect,ref)
        err = norm(e)
        errors.append(err)
        mag = norm(effect)
        add(m,"error_sse",err.sum())
        add(m,"error_l1",abs(e).sum())
        add(m,"exact",(err==0).sum())
        add(m,"over1",(abs(e).max(axis=-1)>1).sum())
        add(m,"effect_sse",mag.sum())
        add(m,"signal_sse",norm(signal).sum())
        add(m,"effect_dot",dot.sum())
        add(m,"effect_weaker",(mag<power).sum())
        add(m,"effect_erased",((mag==0)&(power>0)).sum())
        add(m,"effect_reversed",(dot<0).sum())
        track(m,"peak_error",err,addresses,axis,t)
        if temporal:
            # For tracked contour gradients remove the actual wall/source change first.
            fixed = power == 0
            add(m,"new_on_direct",((abs(effect).max(axis=-1)>1)&fixed).sum())
    delta = errors[1]-errors[0]
    add(out,"chime_closer",(delta<0).sum())
    add(out,"chime_farther",(delta>0).sum())
    add(out,"chime_tied",(delta==0).sum())
    track(out,"worst_loss",delta,addresses,axis,t)
    track(out,"best_gain",-delta,addresses,axis,t)
    if temporal:
        stable = np.all(v==x,axis=-1)
        new = stable & (abs(c-x).max(axis=-1)>1)
        add(out,"direct_stable",(power==0).sum())
        add(out,"v3_stable",stable.sum())
        add(out,"new_on_v3",new.sum())
        add(out,"new_on_both",(new & (power==0)).sum())
        add(out,"new_on_v3_closer",(new & (delta<0)).sum())
        add(out,"new_on_v3_farther",(new & (delta>0)).sum())


def finish(row):
    k,den = row["components"],row["direct_effect_sse"]
    row["direct_effect_rms"] = s.rms(den,k)
    row["direct_signal_rms"] = s.rms(row["direct_signal_sse"],k)
    row["source_signal_rms"] = s.rms(row["source_signal_sse"],k)
    for name in METHODS:
        out = row[name]
        check(out["error_sse"] == out["effect_sse"]+den-2*out["effect_dot"],"energy identity")
        for stat in ("error","signal","effect"):
            out[stat+"_rms"] = s.rms(out[stat+"_sse"],k)
        out["effect_gain"] = round(out["effect_dot"]/den,8) if den else None
        out["effect_ratio"] = s.rms(out["effect_sse"],den)
    row["chime_minus_v3_sse"] = row["chime"]["error_sse"]-row["v3"]["error_sse"]
    return row


def measure(target,v,c):
    for p in (target,v,c):
        check(p.shape==(8,320,320,3) and p.dtype==np.uint8, "expected eight RGB8 frames")
    wall = ~np.logical_or.reduce([s.source(t)[1] for t in range(8)])
    groups, frames = {}, []
    last, previous = None,None
    for t in range(8):
        frame = {"t":t,"two_slot_phase":phase(t)}
        frames.append(frame)
        src,stripe = s.source(t)
        stack = (src,*(p[t].astype(np.int32) for p in (target,v,c)))
        reveal = last & ~stripe if t else np.zeros_like(stripe)
        def sample(label,ims,mask,axis="point",temporal=False,per_frame=False):
            indices = np.nonzero(mask)
            if len(indices[0])==0:
                return
            data = [im[indices] for im in ims]
            for space in ("rgb","colour"):
                values = data if space=="rgb" else [s.colour(im) for im in data]
                for period in ("all",phase(t)):
                    row = groups.setdefault(f"{space}/{period}/{label}",{})
                    extend(row,values,indices,axis,t,temporal)
                if per_frame:
                    row = frame.setdefault(f"{space}/{label}",{})
                    extend(row,values,indices,axis,t,temporal)

        sample("pixels",stack,np.ones_like(stripe),per_frame=True)
        sample("stripe",stack,stripe)
        sample("wall",stack,wall)
        if t:
            sample("reveal",stack,reveal,per_frame=True)
            sample("cover",stack,stripe & ~last)
            sample("wall_step",[p-q for p,q in zip(stack,previous)],wall,temporal=True,per_frame=True)
            def delta(images,past):
                result = [a-np.roll(b,8,axis=1) for a,b in zip(images,past)]
                return result
            check(np.array_equal(np.roll(last,8,axis=1),stripe) and not stripe[:,:8].any(), "motion geometry")
            sample("stripe_step",delta(stack,previous),stripe,temporal=True)
        for axis in ("x","y"):
            masks = s.masks(wall,stripe,reveal,axis)
            edges = [s.edge(p,axis) for p in stack]
            for zone,mask in masks.items():
                sample("edge_"+zone,edges,mask,axis)
            if t:
                mask = masks["contour"]
                check(not mask[:,:8].any() and np.array_equal(np.roll(
                    np.logical_xor(*s.sides(last,axis)),8,axis=1),mask),"contour correspondence")
                sample("contour_step",delta(edges,[s.edge(p,axis) for p in previous]),mask,axis,True,True)
        last,previous = stripe,stack
        for key,row in frame.items():
            if "/" in key:
                finish(row)
    return dict(frames=frames,groups={key:finish(row) for key,row in groups.items()})


def anchors(data,doc):
    groups = data["groups"]
    for name in METHODS:
        ref = doc["methods"][name]["metrics"]
        check(ref["source_rgb_rms"]==groups["rgb/all/pixels"][name]["effect_rms"] and
              ref["frame_effect"]==[item["rgb/pixels"][name]["effect_rms"] for item in data["frames"]]
              and ref["wall_rgb_rms"]==groups["rgb/all/wall"][name]["effect_rms"]
              and ref["source_chroma_rms"]==groups["colour/all/wall"][name]["effect_rms"],
              "matched.py effect disagreement")
        check(ref["reveal_n"]==groups["rgb/all/reveal"]["n"] and
              ref["wall_n"]==groups["rgb/all/wall"]["n"], "wall/reveal counts")
        for zone in ("interior","boundary"):
            check(sum(ref["wall_edges"][axis+"_"+zone]["n"] for axis in ("x","y"))==
                  groups["rgb/all/edge_"+zone]["n"],"wall edges")
    for space in ("rgb","colour"):
        ref = doc["methods"]["chime"]["metrics"][space]
        steps = groups[f"{space}/all/wall_step"]
        check((ref["stable"],ref["new"])==(steps["v3_stable"],steps["new_on_v3"]) and
              ref["per_step_new"]==[f[f"{space}/wall_step"]["new_on_v3"] for f in data["frames"][1:]],
              "matched.py step disagreement")


def report(model,trials):
    pictures,ident,doc = captures(model,trials)
    data = measure(*pictures)
    anchors(data,doc)
    return dict(model=model,scene="stripe",strength=1,frames=8,identity=ident,
                code=dict(score=sha(Path(__file__)),matched=MATCHED,seam=SEAM),
                notes=[
                    "Tanısal hedef D aynı ağın doğal tek geçiş çıktısı. X özgün kaynak. Şeritsiz eş yok.",
                    "RGB ve (R−G,B−G) işaretli kodlar. error = yöntem−D. effect = yöntem−X.",
                    "effect_gain = Σ(etki·(D−X)) / Σ‖D−X‖², effect_ratio = RMS(etki) / RMS(D−X).",
                    "Sinyal gücü ve yönü ayrı göstergelerdir. Kaynağa yaklaşmak tek başına iyileşme değildir.",
                    "reset iki yuvalı yöntemin ilk karesi. Sonra yuva t mod 2, doğrudan yol daima 0.",
                    "wall bütün karelerde açık. reveal ve cover geçiş anı. Kenarlar x ve y çiftlerinin toplamı.",
                    "Sınır ikinci uç 16 katı. only16 ile repeat32 ayrık. Tepe adresi ilk uçtur.",
                    "Zaman adımında çizgi ve kontur önceki x−8 ile eşlenir, duvar sabit. t bitiş karesidir.",
                    "Kararlı adım, kaynak değişimi çıkarıldıktan sonra sıfırdır. Yeni olay en az bir kanalda >1.",
                    "Kontur adımı taşınan kenar gradyanındaki değişimdir. Yeni olaylar piksel hatasıyla toplanmaz.",
                    "Daha yakın ve uzak sayımları vektör başına hata kareleri toplamına göre. Kabul eşiği yok."
                ],measurements=data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model",choices=d.MODELS)
    p.add_argument("--trials",nargs=2,default=["a","b"])
    p.add_argument("--out",type=Path,required=True)
    arg = p.parse_args()
    rec = report(arg.model,arg.trials)
    d.w.save(arg.out,rec)
    print(arg.out,sha(arg.out))
    for zone in ("all/pixels","reset/pixels","slot0/pixels","slot1/pixels","all/reveal",
                 "all/edge_boundary","all/edge_interior","all/contour_step","all/wall_step"):
        row = rec["measurements"]["groups"]["rgb/"+zone]
        print(zone,"n",row["n"],"RMS(V3−D, Chime−D)",row["v3"]["error_rms"],row["chime"]["error_rms"],
              "gain(V3, Chime)",row["v3"]["effect_gain"],row["chime"]["effect_gain"])


if __name__=="__main__":
    main()
