"""Yalnız faz 0 üzerinde, aynı stil veya konumun dışarıda kaldığı çapraz denetim."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[key] = "1"
if hasattr(os, "sched_getaffinity"):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
import numpy as np
from PIL import Image, __version__ as pillow
import transportfit as tf
import agreementfit as af
from tonaltrain import features, STYLES, D, digest
from frontier import stills

PIN = "cb548718a3a7005cbdc7b04d0557903e537a94918ff6f26ffd9dd0495e5aa1c3"
AGREE_PIN = "46973b220cd9533db2295df6fbb170392960ada2cb31dced96e2daf5061888b5"
FIRST_HASH = "75899943e05c27cd92ee78a8312b120dce66095ccb4c90e2e5f73e38120bcfa5"
DEST = D/"evidence/transfercv.json"
SITES = [(i,j) for i in range(8) for j in range(16) if (2*i+j)%4 == 0]
NAMES = ("drift","transport","axial","coupled")
KEYS = ("N1","X","Q","N3")
LEVELS = {"initial":tf.GOAL, "reserve":tf.GOAL-np.array([.10,0.,0.])}


def sources():
    files = ("transfercv.py","agreementfit.py","transportfit.py","tonalfit.py","tonaltrain.py","tonalbound.py",
             "echomodel.py","frontier.py","stills.py","../koruma/pins.json",
             "../koruma/quiet/quiet.py","../koruma/settled.py","../omuz/still.py")
    result = {k:digest(D/k) for k in files}
    assert result["transportfit.py"] == PIN and tf.GOAL.tolist() == [7.46,14.03,1.94]
    assert result["agreementfit.py"] == AGREE_PIN and af.optimize is tf.optimize
    return result


def crops(folder, style, pins):
    # Yalnız faz 0 hücreleri. V3'ün komşu hesabına aynı hücreden bir piksel pay.
    panels = {}
    for step in (1,2,3):
        path = folder/f"witcher3_{style}_{step}pass.jpg"
        assert digest(path) == pins[path.name]
        with Image.open(path) as im:
            assert im.mode == "RGB" and im.size == (5760,1170)
            for panel in ((0,1,2) if step == 1 else (0,1) if step == 2 else (0,2)):
                def box(i,j):
                    left,top = panel*1920+120*j+5, 192+120*i+5
                    return left,top,left+110,top+110
                tiles = np.stack([np.asarray(im.crop(box(i,j))) for i,j in SITES])/255.
                assert tiles.shape == (32,110,110,3)
                panels[step,panel] = tiles
    x,p,q = panels[1,0],panels[1,1],panels[2,1]
    assert np.array_equal(x,panels[2,0]) and np.array_equal(x,panels[3,0])
    v3 = q + np.stack([stills.st.boost(a,b,c) for a,b,c in zip(x,p,q,strict=True)])
    return np.stack([v[:,1:-1,1:-1] for v in (x,p,q,panels[1,2],panels[3,2],v3)])


def matrix(rgb, meet):
    x,p,q = rgb
    mat = np.stack([v.ravel() for v in features(x,p,q)],axis=1)
    assert mat.shape == (x.size,32)
    inputs = (x.ravel(),q.ravel(),None,None)
    if meet:
        masks,bases = af.shapes(mat,inputs)
        w = np.repeat(masks["meet"].ravel(),3)
        assert np.isfinite(w).all() and 0. <= w.min() <= w.max() <= 1.
        active = (1.-w[:,None])*mat
        base = {k:w*d.ravel() for k,d in bases.items()}
    else:
        active,base = tf.moments(mat,inputs)
    assert tuple(base) == NAMES
    return active,base


def targets(images):
    x,_,q,n1,n3 = images
    return tuple(v.ravel() for v in (x,q,n1,n3))


def metrics(y, refs):
    assert np.isfinite(y).all() and 0. <= y.min() <= y.max() <= 1.
    out = dict(zip(KEYS,tf.stats(y,*refs).tolist()))
    out["tiles"] = {}
    for k,ref in zip(KEYS,(refs[2],refs[0],refs[1],refs[3]),strict=True):
        diff = ((y-ref)*255.).reshape(-1,108*108*3)
        values = np.sqrt((diff*diff).mean(axis=1))
        assert abs(np.sqrt(np.mean(values**2))-out[k]) < 1.e-10
        out["tiles"][k] = values.tolist()
    return out


def fold(images, labels, mask, meet):
    train, test = np.flatnonzero(~mask), np.flatnonzero(mask)
    assert not set(train)&set(test) and len(train)+len(test) == 96
    rows = {}
    x = images[:5,train]
    active,base = matrix(x[:3],meet)
    refs = targets(x)
    gram = (active.T@active)*(255.**2/len(active))
    assert np.linalg.eigvalsh(gram).min() > 1.e-9
    for name in NAMES:
        for mode, levels in LEVELS.items():
            trials = tf.optimize(active,gram,refs,base[name],levels)
            last = trials[-1]
            row = rows[name+"/"+mode] = dict(attempts=trials, passed=last["passed"], heldout=None)
            if last["passed"]:
                w = np.asarray(last["weights"])
                assert np.array_equal(np.rint(8192.*w),8192.*w)
                final = refs[1]+tf.limit(refs[1],base[name]+active@w)
                np.testing.assert_allclose(tf.stats(final,*refs),last["final"],rtol=0.,atol=1.e-10)
                assert all(tf.SIGN*(np.array(last["final"][:3])-levels) >= 0.)
    del active,base,x,refs
    # Bütün ağırlıklar dondurulduktan sonra dışarıda bırakılan girişler ölçülür.
    refs = targets(images[:5,test])
    v3 = metrics(images[5,test].ravel(),refs)
    if any(row["passed"] for row in rows.values()):
        active,base = matrix(images[:3,test],meet)
        for key,row in rows.items():
            if row["passed"]:
                name = key.split("/")[0]
                w = np.asarray(row["attempts"][-1]["weights"])
                row["heldout"] = metrics(refs[1]+tf.limit(refs[1],base[name]+active@w),refs)
    return dict(train=[labels[i] for i in train], test=[labels[i] for i in test], V3=v3, runs=rows)


def describe(tag, result):
    print(tag,"V3",*[round(result["V3"][k],5) for k in KEYS],flush=True)
    for key,row in result["runs"].items():
        last = row["attempts"][-1]
        if row["passed"]:
            print(tag,key,*[round(row["heldout"][k],5) for k in KEYS],flush=True)
        else:
            print(tag,key,"başarısız",len(row["attempts"]),last.get("N1floor"),
                  last.get("XQceiling"),last.get("levels"),flush=True)


def evaluate(folder, meet):
    hashes = sources()
    pins = json.loads((D.parent/"koruma/pins.json").read_text())
    images = np.concatenate([crops(folder,s,pins) for s in STYLES],axis=1)
    assert images.shape == (6,96,108,108,3)
    images.flags.writeable = False
    labels = [f"{s}/{16*i+j}" for s in STYLES for i,j in SITES]
    style = np.repeat(STYLES,32)
    region = np.tile([(i+j//4)%4 for i,j in SITES],3)
    report = dict(phase=0,tiles=96,numpy=np.__version__,pillow=pillow,sha256=hashes,
                  order=KEYS, levels={k:v.tolist() for k,v in LEVELS.items()})
    for group,folds,split in (("style",STYLES,style), ("region",range(4),region)):
        part = report[group] = {}
        for tag in folds:
            mask = split==tag
            if group=="region":
                assert all((mask & (style==s)).sum()==8 for s in STYLES)
            row = part[str(tag)] = fold(images,labels,mask,meet)
            describe(tag,row)
        assert sorted(label for row in part.values() for label in row["test"]) == sorted(labels)
    assert sources() == hashes
    return report


def first_hash(result):
    text = json.dumps([result["style"], result["region"]], separators=(",",":"),
                      sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(text.encode()).hexdigest()


def check(result):
    assert result["sha256"] == sources() and first_hash(result) == FIRST_HASH
    assert result["phase"] == 0 and result["tiles"] == 96
    labels = {f"{s}/{16*i+j}" for s in STYLES for i,j in SITES}
    for part, keys in (("style",STYLES), ("region",("0","1","2","3"))):
        for suite in (result, result["meet"]):
            assert tuple(suite[part]) == tuple(keys)
            assert sorted(label for row in suite[part].values() for label in row["test"]) == sorted(labels)
            for key,r in suite[part].items():
                expected = {f"{s}/{16*i+j}" for s in STYLES for i,j in SITES
                            if (s == key if part == "style" else (i+j//4)%4 == int(key))}
                assert set(r["test"]) == expected and set(r["train"]) == labels-expected
                assert len(r["test"])+len(r["train"]) == 96
                assert r["V3"] == result[part][key]["V3"]
                assert set(r["runs"]) == {f"{n}/{mode}" for n in NAMES for mode in LEVELS}
                for variant,model in r["runs"].items():
                    levels = LEVELS[variant.split("/")[1]]
                    last = model["attempts"][-1]
                    assert model["attempts"][0]["levels"] == levels.tolist()
                    assert last["passed"] == model["passed"] == (model["heldout"] is not None)
                    if model["passed"]:
                        assert all(tf.SIGN*(np.asarray(last["final"][:3])-levels) >= 0.)
                        for k in KEYS:
                            z = model["heldout"]
                            assert len(z["tiles"][k]) == len(expected)
                            assert abs(np.sqrt(np.mean(np.square(z["tiles"][k])))-z[k]) < 1.e-10
                    elif "reason" in last:
                        assert len(last["XQceiling"]) == 2 and last["N1floor"] >= 0.
                    else:
                        assert len(model["attempts"]) == 8


def run(folder, reuse):
    hashes = sources()
    if reuse:
        original = json.loads(DEST.read_text())
        assert first_hash(original) == FIRST_HASH
        assert all(hashes[k] == v for k,v in original["sha256"].items() if k != "transfercv.py")
    else:
        original = evaluate(folder,False)
    assert first_hash(original) == FIRST_HASH
    print("İlk 56 kayıt doğrulandı. Meet geçişi başlıyor.",flush=True)
    new = evaluate(folder,True)
    for k in ("phase","tiles","numpy","pillow","order","levels"):
        assert json.dumps(new[k],sort_keys=True) == json.dumps(original[k],sort_keys=True)
    original.update(sha256=hashes, first_hash=FIRST_HASH, meet={k:new[k] for k in ("style","region")})
    check(original)
    return original


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Denetimler etkin olmalı")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path,nargs="?")
    parser.add_argument("--reuse-first",action="store_true",help="Doğrulanmış ilk 56 kaydı koru")
    args = parser.parse_args()
    if args.data is None:
        check(json.loads(DEST.read_text()))
        print("İki geçiş ve 112 kayıt doğrulandı.")
    else:
        result = run(args.data,args.reuse_first)
        DEST.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=1)+"\n")
