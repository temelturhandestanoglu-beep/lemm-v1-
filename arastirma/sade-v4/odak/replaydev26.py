"""26. seri geliştirme verisini GPU olmadan işaretli RGB8 çiftlerinden yeniden hesapla."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import zipfile

import numpy as np

NETS = ("base", "alt")
METHODS = ("V3", "variance", "bridge", "relay", "cadence", "witness", "echo")
OLD = {"flat/walk30": 11172, "dark/rise": 77044, "flat/walk60": 4746, "dark/walk30": 11172}
CAM = {f"{s}/{t}": n for s in ("step", "strand", "inlay")
       for t, n in (("counter", 8485), ("brake", 4537))}
PINS = {
    "local26_old": "852bc60d349b9fb154dddc7bcbbbf7a013806f7230fe265aab365c8d31efb9d7",
    "local26_camera": "f7c17067b30425821e91a9bab138868ddb158c5f361866de5406eb9566f0ffb8",
}
EXTRACTED = {
    "local26_old": "e0570dad636c697e5a805fc81778842ad31764e45aca4c6851e2931ed408e761",
    "local26_camera": "c3c0f56acd03069042992fbe89d62564233dd0cc55484551632f91545c317f41",
}
XYZ = {
    "walk30": "1cb346428a1d79c1fb66b741b0a4bd67132734e9736175c956616173ee2994d8",
    "rise": "e2f0dd37f4ecb0f49336ec5ec8cd062cf48ca35efa4edbe1c6b1649f321397e4",
    "walk60": "1ce7083cf4c9fc2ec8e60e5342ed9bd26bac1ed6abb06213e0935abf98df34e6",
    "counter": "168e055d0350b28d02d3d058f3361acc22935ad737d4fe3193ef66f4aaefb43c",
    "brake": "c259d543837a579c2a42b39177e86b1129e234c06bd502685fb5836363a7af69",
}
JOBS = (
    {"orchardsurface/tmpil6ayty9": ("V3", "aspen", "olive", "cherry", "plum", "quince", "flag"),
     "weight24": ("plum", "constant", "residual", "variance"),
     "transfer25": ("plum", "odds", "curve", "bridge"),
     "relay25": ("plum", "link", "chord", "relay"),
     "reach25": ("plum", "cadence", "reach", "witness"),
     "local26": ("plum", "echo", "_skip1", "_skip2")},
    {"veil25": ("V3", "aspen", "plum", "variance", "bridge", "relay", "witness"),
     "cam26a/run": ("V3", "cadence", "echo", "_skip1", "_skip2")})
LOCAL = {"absolute": "worst", "movement": "worst_step", "chroma": "worst_chroma"}
TITLE = "Sade-V4-Yanki-26"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, pin):
    data = path.read_bytes()
    require(digest(data) == pin, "SHA-256 uyuşmuyor " + path.name)
    return data


def subset(doc):
    records = {}
    for case, rec in doc["records"].items():
        row = records[case] = {"n": rec["n"], "contrasts": {}}
        for key in ("sha", "scores", "jumps", "regressions"):
            row[key] = {m: rec[key][m] for m in METHODS}
        for name in METHODS[1:]:
            k = "V3/" + name
            sample = rec["contrasts"][k]
            obj = row["contrasts"][k] = {a: sample[a] for a in LOCAL}
            for metric in LOCAL.values():
                obj[metric] = {}
                for size in ("pixel", "patch"):
                    hit = sample[metric][size]
                    obj[metric][size] = dict(hit, scores={m: hit["scores"][m] for m in ("V3", name)})
    return json.dumps({"records": records}, sort_keys=True, separators=(",", ":")).encode()


def export(root, scratch):
    """Sadece depo içinde paketleme sırasında adresleri ve ham çiftleri seç."""
    import replay25
    import phaseveil
    root.mkdir(exist_ok=False)
    here = Path(__file__).resolve().parent
    for file in ("replaydev26.py", "test_replaydev26.py", "REPLAYDEV26.md"):
        shutil.copyfile(here / file, root / file)
    for doc, cases, jobs, gen in zip(PINS, (OLD, CAM), JOBS, (replay25, phaseveil)):
        f = doc + ".json"
        (root / f).write_bytes(subset(json.loads(checked(here / "evidence" / f, PINS[doc]))))
        for c in cases:
            tag = c.split("/")[1]
            xyz = np.asarray(gen.coordinates(c), dtype="<i4", order="C")
            require(digest(xyz) == XYZ[tag], c)
            xyz.tofile(root / (tag + ".xyz"))
        for net in NETS:
            data = {case: {} for case in cases}
            for folder, names in jobs.items():
                src = (scratch / folder / (net + ".bin")).read_bytes()
                start = 0
                for c, n in cases.items():
                    for name in names:
                        pair = src[start:start+36*n]
                        start += 36*n
                        require(len(pair) == 36*n, folder)
                        if name in data[c]:
                            require(pair == data[c][name], "Ortak kayıt farklı " + c + "/" + name)
                        data[c][name] = pair
                require(start == len(src), folder)
            for c in cases:
                dest = root / net / c
                dest.mkdir(parents=True)
                for name in METHODS:
                    (dest / (name + ".rgb")).write_bytes(data[c][name])


def geometry(xyz):
    x, y, t = xyz.T
    grid = np.full((216, 384), -1, np.int32)
    grid[y, x] = np.arange(len(x))
    require((grid >= 0).sum() == len(x), "Yinelenen merkez")
    def gather(dy, dx):
        ids = grid[y[:, None] + dy, x[:, None] + dx]
        good = ((ids >= 0) & (t[ids] == t[:, None])).all(1)
        return ids[good]
    def square(w):
        dy, dx = np.mgrid[-w:w+1, -w:w+1]
        return gather(dy.ravel(), dx.ravel())
    box = square(2)
    starts = t[box[:, 12]]
    edges = np.concatenate([gather(np.array([0, i]), np.array([0, 1-i])) for i in (0, 1)])
    return [box[starts == s] for s in np.unique(starts)], square(1), edges


def signals(pair):
    event, control = pair.astype(np.int32)
    e = event - control
    d = np.diff(e, axis=0)
    def opponent(a):
        return a[..., (0, 2)] - a[..., 1:2]
    away = np.maximum(abs(e[1:]) - abs(e[:-1]), 0)
    cross = np.where(e[1:] * e[:-1] < 0, np.minimum(abs(e[:-1]), abs(e[1:])), 0)
    away += cross
    f = dict(absolute=abs(e).sum(2), squared=(e**2).sum(2), movement=(d**2).sum(2),
             chroma=(opponent(e)**2).sum(2), common3=d.sum(2)**2, away=away.sum(2),
             toward=(abs(d)-away).sum(2), cross=cross.sum(2), tv=abs(d).sum(2))
    scene_colour = abs(opponent(np.diff(event, axis=0))).max(2)
    return f, scene_colour, digest(e.astype("<i2"))


def spatial(pair, box, edges):
    a, b = edges.T
    def same(pic):
        return (pic[:, a] == pic[:, b]).all(2)
    novel = same(pair[1]) & ~same(pair[0])
    scene, wall = pair @ np.array([2126, 7152, 722], dtype=np.int32)
    delta = scene[:, box[:, 4], None] - wall[:, box]
    halo = (delta.min(2) > 10000) | (delta.max(2) < -10000)
    return novel, halo


def point(xyz, j, i, offset):
    x, y, start = map(int, xyz[i])
    return dict(x=x, y=y, frame=start+j+offset, age=j+1+offset)


def jumps(xyz, ref, scene):
    stable = ref == 0
    hit = stable & (scene > 1)
    worst = None
    if hit.any():
        j, i = map(int, np.unravel_index(np.where(hit, scene, -1).argmax(), hit.shape))
        worst = dict(**point(xyz, j, i, 1), peak=int(scene[j, i]))
    return dict(stable=stable.sum(1).tolist(), new=hit.sum(1).tolist(), worst=worst)


def extreme(base, values, xyz, groups):
    diff = values-base
    offset = 6-len(diff)
    def report(j, index, selection):
        old, new = (int(a[j, selection].sum()) for a in (base, values))
        return dict(**point(xyz, j, index, offset), delta=new-old, v3=old, value=new)
    j, i = map(int, np.unravel_index(diff.argmax(), diff.shape))
    pixel = report(j, i, i)
    patch = None
    for boxes in groups:
        for j, row in enumerate(diff):
            sums = row[boxes].sum(1, dtype=np.int32)
            i = sums.argmax()
            if patch is None or sums[i] > patch["delta"]:
                patch = report(j, boxes[i, 12], boxes[i])
    return dict(pixel=pixel, patch=patch, losses=int((diff > 0).sum()), gains=int((diff < 0).sum()))


def evaluate(root, case, xyz, rec):
    n = len(xyz)
    boxes, box3, edges = geometry(xyz)
    result = {}
    for name in METHODS:
        label = case + "/" + name
        data = checked(root / case / (name + ".rgb"), rec["sha"][name])
        pair = np.frombuffer(data, np.uint8).reshape(2, 6, n, 3)
        fields, colour, pin = signals(pair)
        novel, halo = spatial(pair, box3, edges)
        totals = {key: v.sum(1).tolist() for key, v in fields.items()}
        require(pin == rec["scores"][name]["signed_sha256"], "İşaretli fark " + label)
        require(totals == rec["scores"][name]["all"], "Yaş toplamları " + label)
        if name == "V3":
            ref, stable, old_novel, old_halo = fields, colour, novel, halo
        j = jumps(xyz, stable, colour)
        require(j == rec["jumps"][name]["scene"]["colour"], "Renk adımları " + label)
        changes = dict(scene_colour=sum(j["new"]), edges=int((novel & ~old_novel).sum()),
                       halo=int((halo & ~old_halo).sum()))
        for k, val in changes.items():
            require(val == rec["regressions"][name]["new"][k], label + "/" + k)
        local = {}
        if name != "V3":
            contrast = rec["contrasts"]["V3/" + name]
            for key, target in LOCAL.items():
                loss = local[key] = extreme(ref[key], fields[key], xyz, boxes)
                require(loss["losses"] == sum(contrast[key]["worse"]) and
                        loss["gains"] == sum(contrast[key]["better"]), label + "/adet")
                for size in ("pixel", "patch"):
                    p, q = loss[size], contrast[target][size]
                    require(all(p[k] == q[k] for k in ("x", "y", "frame", "age", "delta"))
                            and (p["v3"], p["value"]) == (q["scores"]["V3"], q["scores"][name]),
                            label + "/" + target + "/" + size)
        result[name] = dict(**changes, worst_jump=j["worst"], stable=sum(j["stable"]),
                            jumps=j["new"], local=local, **{k: totals[k] for k in LOCAL})
    return result


def replay(root):
    rows = []
    for doc, cases in zip(PINS, (OLD, CAM)):
        records = json.loads(checked(root / (doc + ".json"), EXTRACTED[doc]))["records"]
        require(set(records) == {n+"/"+s for n in NETS for s in cases}, doc)
        for net in NETS:
            for c, n in cases.items():
                case = net + "/" + c
                tag = c.split("/")[1]
                xyz = np.frombuffer(checked(root / (tag + ".xyz"), XYZ[tag]), "<i4").reshape(n, 3)
                require(records[case]["n"] == n, case)
                rows.append(dict(case=case, n=n, data=evaluate(root, case, xyz, records[case])))
    return rows


def csv_file(rows):
    out = io.StringIO(newline="")
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["case", "method", "n", "trail_mae", "movement_rms", "chroma_rms",
                "v3_stable_colour", "scene_colour", "edges", "halo", "worst_jump", "jump_position"]
               + [f"{k}{j+1}" for k in (*LOCAL, "jumps") for j in range(5 if k in ("movement", "jumps") else 6)]
               + [key+"_"+s for key in LOCAL for s in ("gains", "losses", "pixel_delta", "pixel_xy_frame_age",
                                                       "patch_delta", "patch_xy_frame_age")])
    def addr(obj):
        return "/".join(str(obj[k]) for k in ("x", "y", "frame", "age"))
    for row in rows:
        n = row["n"]
        for name, r in row["data"].items():
            a, t, c = [sum(r[k]) for k in LOCAL]
            jump = r["worst_jump"]
            extra = []
            for k in LOCAL:
                if not r["local"]:
                    extra.extend([""]*6)
                    continue
                v = r["local"][k]
                extra.extend([v["gains"], v["losses"], v["pixel"]["delta"], addr(v["pixel"]),
                              v["patch"]["delta"], addr(v["patch"])])
            w.writerow([row["case"], name, n, "%.10f" % (a/(n*18)), "%.10f" % (t/(n*15))**.5,
                        "%.10f" % (c/(n*12))**.5, r["stable"], r["scene_colour"], r["edges"], r["halo"],
                        jump["peak"] if jump else 0, addr(jump) if jump else ""]
                       + [v for k in (*LOCAL, "jumps") for v in r[k]] + extra)
    return out.getvalue().encode()


def html(rows):
    payload = json.dumps(rows, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return PAGE.replace("@ROWS@", payload).encode("utf-8")


PAGE = """<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sade V4 · Yankı / 26 · Geliştirme sonuçları</title>
<style>
:root{--ink:#152d34;--bg:#f5f5ee;--muted:#53666c;--line:#d4ddd7;--good:#00695c;--bad:#ac411d;--teal:#68dcc4}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1250px;margin:auto;padding:0 clamp(14px,4vw,48px) 38px}h1,h2,h3,p{margin:0}h1{font:normal clamp(34px,5.7vw,76px)/1.05 Georgia,serif;letter-spacing:-.04em}
h2{font-size:21px;letter-spacing:-.03em}h3{font-size:16px}.bar,.group{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}
nav{padding:23px 0;border-bottom:1px solid var(--line)}.tag{font-size:12px;font-weight:750;letter-spacing:.12em;text-transform:uppercase}.stamp{background:#e1ebdb;padding:7px 11px;border-radius:4px}
header{padding:26px 0 22px}header p{color:var(--muted);max-width:640px;font-size:16px;margin-top:12px}.group{justify-content:flex-start;gap:10px}
button,select{font:inherit;color:inherit;cursor:pointer}select,.outline{border:1px solid #9dafac;padding:9px 14px;border-radius:6px;background:white;font-weight:650}
select:focus-visible,button:focus-visible,summary:focus-visible{outline:3px solid #de9942;outline-offset:2px}label{font-size:12px;color:var(--muted);display:grid;gap:4px}
label select{color:var(--ink);font-size:15px}.hero{padding:22px 24px;color:#fff;background:#123239;border-radius:12px}
.nums{display:grid;grid-template-columns:repeat(4,1fr);gap:18px}.nums div{border-left:1px solid #4a6368;padding-left:17px}.nums div:first-child{border:0;padding-left:0}
.nums span,.nums small{font-size:13px;color:#ccdedf}.nums strong{display:block;font-size:clamp(28px,3.2vw,45px);line-height:1.3;letter-spacing:-.045em}
.nums em{font-style:normal;color:var(--teal);font-weight:700;margin-left:6px}.nums div:last-child strong{color:#ffb486}
#lead{font-size:15px;font-weight:600;border-top:1px solid #49666b;padding-top:15px;margin-top:18px}.split{display:grid;grid-template-columns:1.22fr 1fr;gap:14px;margin:14px 0 28px}
.card{padding:18px 20px;border:1px solid var(--line);border-radius:11px;background:white;min-width:0}.muted,small{color:var(--muted);font-size:13px}.plus{color:var(--bad)}.good{color:var(--good)}
.rule{display:grid;gap:12px;margin-top:15px}.rule button{display:flex;width:100%;text-align:left;align-items:center;justify-content:space-between;border:0;border-top:1px solid var(--line);padding:10px 0 0;background:transparent;font-size:14px;gap:10px}.rule button:hover b,.pick:hover{text-decoration:underline}.rule strong{font-size:20px}
#plot svg{width:100%;height:auto;display:block}.legend{display:flex;gap:14px;align-items:center;font-size:12px;font-weight:700}
#table{overflow:auto;border:1px solid var(--line);border-radius:10px;margin:14px 0}table{border-collapse:collapse;background:white;width:100%;font-size:14px;text-align:right;white-space:nowrap}
th,td{padding:10px 12px;border-bottom:1px solid #e0e6e1}th{background:#e4ebe6;text-align:right;font-size:13px}th:first-child,td:first-child{text-align:left}
th button,.pick{background:none;border:0;font-weight:650;padding:0}.pick{display:block;color:var(--good)}.on td{background:#e0f2ed}.on td:first-child{box-shadow:inset 4px 0 var(--good)}
tbody tr:hover td{background:#ecf4ef}td small{display:block;font-size:12px}td strong{font-weight:650}.tip{font-size:13px;color:var(--muted);margin-top:4px}
details{background:#e9ede6;border-radius:8px;padding:13px 18px;margin:10px 0}summary{cursor:pointer;font-weight:bold}details p{margin-top:12px;max-width:94ch}footer{margin:20px 0;color:var(--muted);font-size:13px}
@media(max-width:850px){.split{grid-template-columns:1fr}.nums{grid-template-columns:1fr 1fr}.nums div:nth-child(3){border-left:none;padding-left:0}header{padding:18px 0}.card,.hero{padding:15px}#table{max-height:70vh}thead{position:sticky;top:0}th,td{padding:8px 9px}}
@media(max-width:480px){.nums div{padding-left:8px}.nums{gap:12px}.nums em{display:block;margin-left:0}.bar{gap:10px}.nums small{font-size:12px}.rule button{font-size:13px}.stamp{font-size:10px}header p{font-size:14px}.hero{padding:14px}.card{padding:13px}}
</style></head><body><main>
<nav class="bar"><div class="tag">SADE V4 &nbsp; / &nbsp; YANKI &nbsp; · &nbsp; 26</div><span class="tag stamp">Geliştirme &nbsp; · &nbsp; Güç 3,00</span></nav>
<header class="bar"><div><h1 id="title">Echo ve V3</h1>
<p>Aynı noktada olaylı ve olaysız görüntü ne kadar ayrışıyor? İki vekil ağda 20 koşul, altı kare ve beş geçiş incelendi.</p></div>
<div class="group"><label>V3 ile karşılaştır<select id="model"></select></label>
<label>Vekil ağ<select id="net"><option value="">İki ağ</option><option>base</option><option>alt</option></select></label></div></header>
<section class="hero" aria-live="polite"><div class="nums" id="nums"></div><p id="lead"></p></section>
<div class="split">
<section class="card" id="detail"><div class="bar"><h2 id="which"></h2><div id="legend" class="legend"></div></div>
<div class="muted" id="hint"></div><div id="plot"></div><div id="foot" class="tip"></div></section>
<section class="card"><div class="bar"><h2>En büyük yerel kayıplar</h2><select aria-label="Kayıp ölçüsü" id="loss"><option value="absolute">İz</option><option value="movement">Dalgalanma</option><option value="chroma">Renk</option></select></div>
<div class="tip" id="unit"></div><div id="bad" class="rule"></div></section>
</div>
<section><div class="bar"><div><h2 id="gridtitle">Koşullara göre</h2><p class="tip">Üstte seçilen yöntem, altında V3. Başlıklardan sıralayın, koşula dokunarak grafiği açın.</p></div>
<button class="outline" id="download">CSV indir ↓</button></div><div id="table" tabindex="0" role="region" aria-label="Koşul karşılaştırmaları"><table>
<thead id="head"></thead><tbody id="body"></tbody></table></div></section>
<details><summary>Ölçüler nasıl okunur?</summary>
<p>Görüntülerde aynı merkezin olaylı ve olaysız RGB8 değerleri arasındaki işaretli farkı e ile gösteriyoruz. İz, altı karede kanal başına ortalama |e|. Dalgalanma, beş ardışık e değişiminin karelerinin ortalamasının karekökü. Renk, e içindeki R−G ve B−G farklarının karelerinin ortalamasının karekökü. Üstte her merkez eşit ağırlık taşır. Küçük değer daha iyidir.</p>
<p>Yeni renk adımı yalnız olaylı görüntüde ölçülür. V3’te hem R−G hem B−G değişimi sıfırken seçilen yöntemde en az birinin mutlak değişimi bir kodu aşar. Her merkez ve geçiş bir kez sayılır. Kontrol görüntüsünün farkı bu sayıdan düşülmez.</p>
<p>Yeni kenarda, olaysız eşte aynı RGB değerinde olan yatay veya dikey iki komşu olaylı karede ayrılır ve V3’te bu durum yoktur. Taşmada, olaylı merkezin kod değerleriyle hesaplanan Rec.709 parlaklığı olaysız 3×3 aralığının birden fazla kod dışındadır ve V3’te aynı ihlal yoktur. Bu iki gösterge algısal değerlendirmenin yerini tutmaz.</p>
<p>Yerel kayıp, aynı adreste yöntem toplamından V3 toplamı çıkarılarak bulunur. 5×5 penceredeki 25 merkezin açılma karesi aynıdır. Koordinat ve kareler sıfırdan, yaşlar birden başlar. Grafikte her merkezin ilk örneği yaş 1’dir.</p></details>
<details><summary>Sahne adları ve kapsam</summary><p>Her ağda dört eski koşul düz veya koyu duvarda hareket ve ışık değişimini, altı kamera koşulu basamak, tel ve kakma dokusunda karşı hareket ve freni kapsar. 384×216 görüntülerden seçilmiş merkezlerin altı ardışık RGB8 kaydı kullanıldı.</p>
<p>20 koşulun tümü geliştirmeye açıktı. Sonuçlar bağımsız sınavı, oyun içi hızı, gecikmeyi veya sürüm uygunluğunu ölçmez. Önceki seride kullanılan 12 kamera koşulu bu sayıya dahildir.</p></details>
<p class="tip">Domain ve Accord, bazı komşuları ortak örnekleme alanının dışında okuduğu için bu karşılaştırmadan çıkarıldı. Echo bu denetimi geçti.</p>
<footer>Sade V4 · 26. seri &nbsp; / &nbsp; 7 yöntem · 140 olaylı ve olaysız görüntü çifti &nbsp; / &nbsp; Çevrimdışı inceleme</footer>
</main><script>
"use strict";
const data=@ROWS@;
const $=x=>document.getElementById(x), fmt=(n,d=0)=>n.toLocaleString("tr-TR",{minimumFractionDigits:d,maximumFractionDigits:d});
const sum=arr=>arr.reduce((a,b)=>a+b,0), title=s=>s[0].toUpperCase()+s.slice(1);
const cols=["Koşul","Merkez","İz","Dalgalanma","Renk","Yeni adım","Yeni kenar","Taşma","5×5 iz Δ"];
let key=5, dir=-1, pick="", rows=[], method;
$("model").innerHTML=Object.keys(data[0].data).slice(1).map(n=>'<option value="'+n+'">'+title(n)+'</option>').join("");
$("model").value="echo";
function measures(group,m){
 const count=sum(group.map(r=>r.n)), total=k=>sum(group.map(r=>sum(r.data[m][k])));
 return [total("absolute")/(18*count),Math.sqrt(total("movement")/(15*count)),Math.sqrt(total("chroma")/(12*count))];
}
function entries(r){
 const a=r.data[method];
 return [r.case,r.n,...measures([r],method),a.scene_colour,a.edges,a.halo,a.local.absolute.patch.delta];
}
function address(p){return "("+p.x+", "+p.y+") · kare "+p.frame+" · yaş "+p.age}
function openCase(name){
 pick=name; render();
 $("detail").scrollIntoView({block:"center"});
}
function plot(r){
 const a=r.data[method], b=r.data.V3, seq=m=>m.absolute.map(t=>t/(3*r.n)), v=seq(b), u=seq(a);
 const cap=Math.max(...v,...u,0.0001)*1.1, X=i=>55+i*95, Y=n=>154-131*n/cap;
 $("which").textContent=r.case;
 $("hint").textContent=fmt(r.n)+" merkez · Yaşa göre ortalama iz";
 $("legend").innerHTML='<span style="color:#687b94">┄ V3</span><span class="good">━ '+title(method)+'</span>';
 let svg='<svg viewBox="0 0 560 193" role="img" aria-label="Altı yaşta kanal başına iz"><g font-size="12" fill="#53666c">';
 for(let i=0;i<=3;i++){
   let val=i*cap/3,y=Y(val);
   svg+='<text x="44" y="'+(y+4)+'" text-anchor="end">'+fmt(val,3)+'</text><path d="M55 '+y+' H540" stroke="#d5dddd"/>';
 }
 [v,u].forEach((seq,j)=>{
   let color=j?"#00695c":"#687b94";
   svg+='<polyline fill="none" stroke="'+color+'" stroke-width="3" '+(j?"":'stroke-dasharray="5 4"')+' points="'+seq.map((t,i)=>X(i)+","+Y(t)).join(" ")+'"/>';
   seq.forEach((t,i)=>{
     svg+='<circle cx="'+X(i)+'" cy="'+Y(t)+'" r="4" stroke="'+color+'" stroke-width="2" fill="white"><title>Yaş '+(i+1)+' · '+(j?title(method):"V3")+' '+fmt(t,6)+'</title></circle>';
     if(!j)svg+='<text x="'+X(i)+'" y="178" text-anchor="middle">'+(i+1)+'</text>';
   });
 });
 $("plot").innerHTML=svg+"</g></svg>";
 let worse=u.flatMap((n,i)=>n>v[i]?[i+1]:[]);
 $("foot").textContent=(worse.length?"V3’ten fazla iz görülen yaşlar "+worse.join(", ")+".":"Altı yaşın hiçbirinde ortalama iz V3’ü aşmadı.")+" Beş geçişte yeni renk adımları "+a.jumps.map(n=>fmt(n)).join(" · ")+".";
}
function losses(){
 const k=$("loss").value;
 $("unit").textContent=(k==="absolute"?"Mutlak RGB toplamı":"Kareler toplamı")+" · V3 → "+title(method)+" · Seçili ağlar";
 const panel=$("bad");panel.innerHTML="";
 for (const s of ["pixel","patch","jump"]){
   const hit=r=>s==="jump"?r.data[method].worst_jump:r.data[method].local[k][s];
   const rank=r=>s==="jump"?(hit(r)?.peak||0):hit(r).delta;
   const r=rows.reduce((a,b)=>rank(b)>rank(a)?b:a), p=hit(r);
   if(!p)continue;
   let btn=document.createElement("button");
   const label={pixel:"Piksel",patch:"5×5 alan",jump:"En büyük yeni renk adımı"}[s];
   btn.innerHTML="<span><b>"+label+"</b> · "+r.case+"<br><small>"+address(p)+"</small></span><span style='text-align:right'><strong class='plus'>"+(s==="jump"?fmt(p.peak)+" kod":(p.delta>0?"+":"")+fmt(p.delta))+"</strong>"+(s==="jump"?"":"<br><small>"+fmt(p.v3)+" → "+fmt(p.value)+"</small>")+"</span>";
   btn.onclick=()=>openCase(r.case);panel.appendChild(btn);
 }
}
function render(){
 method=$("model").value;
 rows=data.filter(r=>r.case.startsWith($("net").value));
 const a=measures(rows,method),b=measures(rows,"V3");
 $("title").textContent=title(method)+" ve V3";
 $("gridtitle").textContent=rows.length+" koşul · "+title(method)+" ve V3";
 const wins=rows.filter(r=>measures([r],method).every((m,i)=>m<measures([r],"V3")[i])).length;
 const first=rows.filter(r=>r.data[method].absolute[0]>r.data.V3.absolute[0]).length;
 const total=k=>sum(rows.map(r=>r.data[method][k]));
 $("nums").innerHTML=["Ortalama iz","Dalgalanma · RMS","Renk · RMS"].map((name,i)=>{
   let diff=100*(a[i]/b[i]-1);
   return "<div><span>"+name+"</span><strong>"+fmt(a[i],4)+"</strong><small>V3 "+fmt(b[i],4)+"<em>"+(diff>0?"+":"")+fmt(diff,1)+"%</em></small></div>";
 }).join("")+"<div><span>Yeni renk adımı &gt; 1</span><strong>"+fmt(total("scene_colour"))+"</strong><small>V3 sabitken "+fmt(total("stable"))+" geçişte</small></div>";
 const outcome=wins===rows.length?rows.length+" koşulun tümünde":rows.length+" koşulun "+wins+" tanesinde";
 $("lead").textContent=outcome+" üç ortalama da V3’ten düşük. "+(first?first+" koşulda ilk karede iz daha yüksek.":"İlk karede ortalama iz hiçbir koşulda V3’ü aşmadı.");
 losses();
 $("head").innerHTML="<tr>"+cols.map((c,i)=>"<th "+(i===key?'aria-sort="'+(dir===1?"ascending":"descending")+'"':"")+"><button>"+c+(key===i?(dir>0?" ↑":" ↓"):"")+"</button></th>").join("")+"</tr>";
 $("head").querySelectorAll("button").forEach((h,i)=>h.onclick=()=>{dir=i===key?-dir:(i===0?1:-1);key=i;render()});
 rows.sort((x,y)=>{
   const a=entries(x)[key],b=entries(y)[key];
   return dir*(key===0?a.localeCompare(b):a-b);
 });
 if(!rows.some(r=>r.case===pick)) pick=rows[0].case;
 plot(rows.find(r=>r.case===pick));
 $("body").innerHTML=rows.map(r=>{
   const a=entries(r),b=measures([r],"V3");
   const cells=b.map((v,i)=>'<td><strong class="'+(a[i+2]<v?"good":"plus")+'">'+fmt(a[i+2],5)+'</strong><small>'+fmt(v,5)+'</small></td>').join("");
   return '<tr class="'+(pick===r.case?"on":"")+'"><td><button class="pick">'+r.case+'</button></td><td>'+fmt(r.n)+'</td>'+cells+a.slice(5).map((v,i)=>'<td class="'+(i===3&&v>0?"plus":"")+'">'+(i===3&&v>0?"+":"")+fmt(v)+'</td>').join("")+"</tr>";
 }).join("");
 $("body").querySelectorAll("button").forEach((btn,i)=>btn.onclick=()=>openCase(rows[i].case));
}
$("download").onclick=()=>{
 const text=[["Yöntem",...cols,"V3 iz","V3 dalgalanma","V3 renk"],...rows.map(r=>[method,...entries(r),...measures([r],"V3")])].map(v=>v.join(",")).join("\\n");
 const url=URL.createObjectURL(new Blob([text],{type:"text/csv;charset=utf-8"}));
 const a=document.createElement("a");a.href=url;a.download=method+"-v3.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),500);
};
for (let k of ["net","model"]) $(k).onchange=()=>{pick="";render()};
$("loss").onchange=losses;render();
</script></body></html>
"""


def archive(root, path):
    files = sorted(p for p in root.rglob("*") if p.is_file())
    sums = root / "SHA256SUMS"
    sums.write_bytes("".join(digest(p.read_bytes())+"  "+p.relative_to(root).as_posix()+"\n"
                             for p in files).encode())
    with zipfile.ZipFile(path, "w") as z:
        for f in files + [sums]:
            info = zipfile.ZipInfo(f.relative_to(root).as_posix(), date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            z.writestr(info, f.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)


def verify(root):
    for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        h, name = line.split("  ")
        require((root / name).resolve().is_relative_to(root.resolve()), name)
        checked(root / name, h)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, help="Depodan boş bir paket dizini üret")
    parser.add_argument("--scratch", type=Path, default=Path("/workspace/scratch"))
    parser.add_argument("--out", type=Path, default=Path("/workspace"))
    args = parser.parse_args()
    root = args.build or Path(__file__).resolve().parent
    if args.build:
        export(root, args.scratch)
    else:
        verify(root)
    rows = replay(root)
    for filename, data in ((TITLE + ".html", html(rows)), ("scores.csv", csv_file(rows))):
        if args.build:
            (root / filename).write_bytes(data)
        else:
            require((root / filename).read_bytes() == data, filename + " yeniden üretilemedi")
    if args.build:
        archive(root, args.out / (TITLE + ".zip"))
        shutil.copyfile(root / (TITLE + ".html"), args.out / (TITLE + ".html"))
    print(len(rows), "koşul,", sum(row["n"] for row in rows), "merkez,",
          len(rows)*len(METHODS), "çift,", 6*len(rows)*(len(METHODS)-1), "tepe doğrulandı")
    for name in METHODS:
        print(name, "yeni renk adımı", sum(row["data"][name]["scene_colour"] for row in rows))


if __name__ == "__main__":
    main()
