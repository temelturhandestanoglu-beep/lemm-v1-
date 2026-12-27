"""Kayıtlı ikinci ağın tek renk kenarını RGB8 eşleriyle yeniden çözümle. Yalnız CPU."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np

D = Path(__file__).resolve().parent
E = D / "evidence"
OUT = E / "fringe36.json"
TAGS = ("blind26a", *("rb26"+c for c in "bcde"), *(f"rb{i}a" for i in range(27, 36)))
DOCS = "f383af92728ab3f1f647321120238e2eabc843c110d3c568c2fda98690c59e15"
PINS = {"blind26.py": "defb575fb1e146f2d2115db4a187dbf1774c877cca5d2384fc67198e02140096",
        "phaseveil.py": "4174b1a961d51436df418ee826af37fc0c0757816d00125a16f6f46c7c2ec2b4",
        "evidence/blind26_scene.json": "fff8cf98351773dc9f1961510a38cff98df114a1af3718117dded3dab8acaeb0"}
CASE = "warm_near/jitter_offset"
XY = (259, 82)
PATCH = (258, 84)
DETAIL = ("V3", "pinion", "heddle", "flax", "satin", "mast", "davit", "cleat")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(data):
    return sha256(data).hexdigest()


def scene():
    for name, pin in PINS.items():
        require(digest((D/name).read_bytes()) == pin, name)
    return SimpleNamespace(**runpy.run_path(str(D/"blind26.py")))


def row(xyz, xy):
    match = np.flatnonzero((xyz[:, :2] == xy).all(1))
    require(match.size == 1, f"adres {xy}")
    return int(match[0])


def support(rgb, x, y):
    """Yalnız renk geometrisi. Ağ ölçümü ve güven bilgisi bu izde yok."""
    axes = np.array([[0, 0], [-1, 0], [1, 0], [0, -1], [0, 1]])
    def cross(u, v):
        return rgb[v+axes[:, 1], u+axes[:, 0], :3]
    return dict(center_left_right_up_down=cross(x, y).tolist(),
                flat_at=[[x+int(dx), y+int(dy)] for dx, dy in axes[1:]
                         if np.all(cross(x+dx, y+dy) == rgb[y, x, :3])])


def fixture(b):
    archive = json.loads(b.RECORD.read_bytes())["cases"]
    xyz = b.coordinates(CASE)
    x, y = XY
    i = row(xyz, XY)
    require(xyz[i, 2] == 1, "ilk görünür kare")
    for c in b.CASES:
        ref = archive[c]
        uv = b.coordinates(c)
        require(digest(uv) == ref["address_sha256"], c+" adresleri")
        shift = b.offset(b.parts(c)[1])
        require(np.array_equal(uv, xyz + (*shift, 0) - np.array((*b.SHIFT, 0))), "çeviri "+c)
    masks = b.groups(CASE)
    require(digest(np.stack(list(masks.values()))) == archive[CASE]["masks_sha256"], "maskeler")
    frames = []
    for name, front in (("event", True), ("control", False)):
        h = sha256()
        for f in range(b.LENGTH):
            rgb, motion, z = b.planes(CASE, f, front)
            for a in (rgb, motion, z):
                h.update(a)
            if front and f <= 6:
                frames.append(dict(frame=f, motion=motion[y, x].tolist(), z=float(z[y, x]),
                                   **support(rgb, x, y)))
            elif not front and f <= 6:
                frames[f]["bare"] = rgb[y, x, :3].tolist()
        require(h.hexdigest() == archive[CASE]["frames_sha256"][name], name)
    bits = b.layers(b.parts(CASE)[1])
    require(digest(bits) == archive[CASE]["layers_sha256"], "örtü")
    return xyz, i, dict(row=i, address=xyz[i].tolist(), n=len(xyz),
                        groups=[k for k, mask in masks.items() if mask[i]],
                        previous_far_samples=int((bits[0, y, x] >> 5) & 31), frames=frames)


def boxes(xyz):
    """Tek yaşın 25 örneğinin de bulunduğu merkezler."""
    x, y, t = xyz.T
    require(x.min() >= 2 and y.min() >= 2 and len(np.unique(xyz[:, :2], axis=0)) == len(x), "alan")
    lookup = np.full((y.max()+3, x.max()+3), -1, np.int32)
    lookup[y, x] = np.arange(len(x))
    a = np.stack([lookup[y+v, x+u] for v in range(-2, 3) for u in range(-2, 3)], 1)
    valid = ((a >= 0) & (t[a] == t[:, None])).all(1)
    return a[valid][np.argsort(t[valid], kind="stable")]


def fields(pair):
    require(pair.dtype == np.uint8 and pair.ndim == 4 and pair.shape[:2] == (2, 6)
            and pair.shape[-1] == 3, "RGB8 düzeni")
    e, c = pair.astype(np.int32)
    r = e-c
    d = np.diff(r, axis=0)
    rgb = np.diff(e, axis=0)
    hue = rgb[..., (0, 2)]-rgb[..., 1:2]
    return SimpleNamespace(pair=pair, r=r, step=d, hue=hue, energy=(d*d).sum(2))


def observation(a, i):
    return dict(event=a.pair[0, :, i].tolist(), bare=a.pair[1, :, i].tolist(),
                residual=a.r[:, i].tolist(), step=a.step[:, i].tolist(),
                movement=a.energy[:, i].tolist(), event_opponent_step=a.hue[:, i].tolist())


def peak(xyz, values, boxes5=None):
    data = values if boxes5 is None else values[:, boxes5].sum(2)
    u, j = np.unravel_index(data.argmax(), data.shape)
    if boxes5 is not None:
        # Eşitlikte en erken açılma, sonra yaş, sonra satır sırası.
        t = xyz[boxes5[:, 12], 2]
        first = t[(data == data.max()).any(0)].min()
        u, j = np.unravel_index(np.where(t == first, data, np.iinfo(np.int64).min).argmax(), data.shape)
    i = j if boxes5 is None else boxes5[j, 12]
    x, y, start = map(int, xyz[i])
    return dict(x=x, y=y, age=int(u)+2, frame=start+int(u)+1, delta=int(data[u, j]))


def groups(base):
    h = sha256()
    for tag in TAGS:
        root = base/tag
        if tag == "blind26a":
            rn, sn = "blind26_capture", "scoreblind26"
        else:
            root, rn, sn = root/"run", tag+"_record", tag+"_score"
        rec, scores = ((E/(f+".json")).read_bytes() for f in (rn, sn))
        h.update(rec)
        h.update(scores)
        s = json.loads(scores)
        require((root/"record.json").read_bytes() == rec and digest(rec) == s["record_sha256"], tag+" köken")
        require(s["strength"] == 3 and json.loads(rec)["files"] == s["files"], tag+" kayıt")
        trace = root/"alt.bin"
        pin = digest(trace.read_bytes())
        require(pin == s["files"]["alt"]["trace"], tag+" iz")
        methods = s.get("live", s["names"])
        yield tag, s, trace, methods, dict(record=digest(rec), score=digest(scores), alt=pin, methods=methods)
    require(h.hexdigest() == DOCS, "28 kaynak belgesi değişmiş")


def scan(b, base, xyz, i):
    box = boxes(xyz)
    patch = box[row(xyz[box[:, 12]], PATCH)]
    require(i in patch and np.all(xyz[patch, 2] == 1), "hedef yama")
    pins, results, series = {}, {}, {}
    twins = {c: dict(address=b.coordinates(c)[i].tolist(), methods={}) for c in b.CASES}
    refs = {}
    for tag, s, trace, methods, info in groups(base):
        pins[tag] = info
        require(methods[0] == "V3", tag)
        for case, block in b.blocks(trace, methods):
            rec = s["records"]["alt/"+case]
            require(rec["patches"] == len(box) and rec["n"] == len(xyz), "alan "+case)
            for k, p in zip(methods, block):
                pin = digest(p)
                require(pin == rec["sha"][k] == s["files"]["alt"]["cases"][case][k], tag+"/"+case+"/"+k)
                if k == "V3":
                    require(refs.setdefault(case, pin) == pin, "V3 eşliği")
                a = fields(p)
                score = rec["scores"][k]
                require(digest(a.r.astype("<i2")) == score["signed_sha256"]
                        and a.energy.sum(1).tolist() == score["all"]["movement"], "hareket "+tag+"/"+k)
                if k in DETAIL:
                    twins[case]["methods"][k] = dict(rgb=p[:, :2, i].tolist(), energy=int(a.energy[0, i]))
                if case != CASE or (k == "V3" and k in results):
                    continue
                require(k not in results, k)
                peaks = dict(pixel=peak(xyz, a.energy), patch=peak(xyz, a.energy, box))
                for label, hit in peaks.items():
                    old = rec["peaks"][k]["worst_step"][label]
                    require(all(old[f] == v for f, v in hit.items()), f"tepe {tag}/{label}/{k}")
                first = xyz[:, 2] == 1
                results[k] = dict(source=tag, **observation(a, i), patch=int(a.energy[0, patch].sum()),
                                  frame2=int(a.energy[0, first].sum()), peaks=peaks)
                if k in DETAIL:
                    series[k] = a
    return pins, results, twins, series, box, patch


def compare(xyz, a, b, box, patch):
    diff = a.energy-b.energy
    def changes(z):
        return dict(n=int(z.size), increased=int((z > 0).sum()), decreased=int((z < 0).sum()),
                    loss=int(z[z > 0].sum()), gain=-int(z[z < 0].sum()), net=int(z.sum()))
    first = xyz[:, 2] == 1
    return dict(all=changes(diff), frame2=changes(diff[0, first]), patch=changes(diff[0, patch]),
                worst_pixel=peak(xyz, diff), worst_patch=peak(xyz, diff, box),
                clean_differ=int(np.any(a.pair[1] != b.pair[1], axis=2).sum()),
                event_differ=int(np.any(a.pair[0] != b.pair[0], axis=2).sum()))


def context(b, xyz, series, patch):
    rows = []
    rgba = b.planes(CASE, 1)[0]
    for j in patch:
        x, y = map(int, xyz[j, :2])
        rowdata = dict(x=x, y=y, energy={k: int(a.energy[0, j]) for k, a in series.items()})
        if rowdata["energy"]["mast"] != rowdata["energy"]["pinion"]:
            rowdata.update(support(rgba, x, y))
            rowdata["initial"] = {k: dict(pair=a.pair[:, :2, j].tolist(), step=a.step[0, j].tolist())
                                  for k, a in series.items()}
        rows.append(rowdata)
    return rows


def inputs(b):
    """Her paletin yer değiştirme eşinde aynı konuma hizalanmış yerel girdi."""
    result = {}
    for case in b.CASES:
        surface, variant = b.parts(case)
        x, y = np.array(XY)-b.SHIFT+b.offset(variant)
        hashes = []
        for t in range(3):
            h = sha256()
            for plane in b.planes(case, t):
                h.update(np.ascontiguousarray(plane[y-6:y+7, x-6:x+7]))
            hashes.append(h.hexdigest())
        result[case] = hashes
    return result


def evaluate(base):
    b = scene()
    xyz, i, site = fixture(b)
    pins, methods, twins, series, box, patch = scan(b, base, xyz, i)
    vs = {k: {ref: compare(xyz, series[k], series[ref], box, patch)
              for ref in ("V3", "pinion", "heddle", "satin")} for k in ("mast", "davit", "cleat")}
    return dict(network="alt", case=CASE, strength=3, site=site, frame2_n=int((xyz[:, 2] == 1).sum()),
                docs_sha256=DOCS, sources=PINS, archives=pins, methods=methods, vs=vs,
                patch_center=list(PATCH), complete_boxes=len(box), patch=context(b, xyz, series, patch),
                twins=twins, input_13x13_t012=inputs(b))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("/workspace/scratch"))
    p.add_argument("--record", action="store_true", help="ilk kayıt, var olan dosyayı değiştirmez")
    args = p.parse_args()
    result = evaluate(args.root)
    if args.record:
        with OUT.open("x") as f:
            json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
    else:
        require(json.loads(OUT.read_bytes()) == result, "kanıt uyuşmuyor")
    print(CASE, XY, len(result["archives"]), len(result["methods"]), result["methods"]["mast"]["movement"])


if __name__ == "__main__":
    main()
