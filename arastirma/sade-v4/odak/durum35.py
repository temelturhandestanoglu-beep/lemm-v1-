"""Build a Turkish offline status report from the verified review files, without running a renderer."""
import argparse
import csv
from hashlib import sha256
from html import escape
import io
import json
import math
from pathlib import Path

D = Path(__file__).resolve().parent
E = D/"evidence"
TITLE = "Sade-V4-Durum-35"
LINK = "https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.1.19-sade-v4/arastirma/sade-v4/odak"
KEYS = ("mae", "temporal", "chroma")
SUITES = {"pinion31": ("pinion",), "heddle32": ("heddle", "flax", "satin"),
          "pawl33": ("pawl", "ratchet", "axle"), "rudder34": ("rudder", "skeg", "tiller"),
          "mast35": ("mast", "davit", "cleat")}
GROUPS = {"orchard": "Duvar ve doku", "plates": "İki levha", "fringe": "Çift saçak",
          "light": "Işık ve gölge", "harbor": "Hareketli kamera"}
MODES = {"exact": "Doğru", "spill": "Örtücüden taşan", "missing": "Eksik"}
BRAKE = ("V3", "heddle", "rudder", "skeg", "tiller")
PINS = {
    "mast35_review":"ecb058898bbf67f5ec2697e2bdd24f919588c9ef68d440b3dfd06325a344d5af",
    "mast35brake":"4c3004850f922e702187087d01dcce0fa856d4dea7a31c393ff2afcca6193ca9",
    "cut34_review":"568b150dce4395793b2a4fd3fb5ab8d917275692e9233efabc3b5f2163ef63f8",
    "cut34_score":"a9fc053d4044b6d259fbec50404e74e70972e89d014bcd0529acab6351a2fd6b",
    "pinion31_review": "9040d6e500d049c67b05ac87a409e711cd4ddd62213946fec12730c2acf8bbf3",
    "heddle32_review": "419026332f179c779624bf5eea0ca66577231b095a49936078e47774d73b2b56",
    "pawl33_review": "aa5340d7d2c0ba59d379ef2cfd3960fa4429f63fafc4d0a4fd8c0708d0c6019e",
    "rudder34_review": "627a1cf2656cc6f3084a2488faee447b99ef8a8847514fd4a29291279cfb5965",
    "rudder34brake": "47f689576483263ac564b001c8d67084ef4611df55995e1cb06d8b9c5c449fee",
    "drift31_review": "c23c4a8510b2f427bb09044513d05cbe22d822ae589d232065346178f340d45e",
}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def number(value, digits=0):
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def percent(a, b, digits=3):
    return "%"+number(100*(1-b/a), digits)


def name(k):
    return k if k == "V3" else k.capitalize()


def weighted(rows, method):
    total = sum(row["n"] for row in rows)
    def mean(k):
        power = 1 if k == "mae" else 2
        return (sum(row["n"]*row["values"][method]["means"][k]**power for row in rows)/total)**(1/power)
    return {k: mean(k) for k in KEYS}


def check_suite(doc, part, names):
    require(doc["strength"] == part["strength"] == 3. and doc["scope"] == part["scope"] == "development",
            "Güç veya deney kapsamı")
    require(tuple(doc["groups"]) == tuple(GROUPS) and tuple(part["groups"]) == tuple(GROUPS)[:4]
            and all(doc["groups"][k] == g for k, g in part["groups"].items())
            and doc["original44"] == part["original44"], "44 koşul denetimi")
    require(tuple(len(g["records"]) for g in doc["groups"].values()) == (8, 12, 16, 8, 8), "Grup kapsamı")
    flat = {k+"/"+tag: row for k, g in doc["groups"].items() for tag, row in g["records"].items()}
    rows = list(flat.values())
    require(sum(r["n"] for r in rows) == 613080 and all(r["n"] > 0 for r in rows), "Merkez sayısı")
    for n in ("V3", "shuttle", *names):
        total = doc["totals"][n]
        losses = [tag for tag, row in flat.items() if any(row["values"][n]["means"][k] >
                  row["values"]["V3"]["means"][k] for k in KEYS)]
        require(total["centres"] == 613080 and total["means"] == weighted(rows, n)
                and losses == total["loss"], "Koşul ortalamaları "+n)
        for metric in ("steps", "halo"):
            values = [r["values"][n][metric] for r in rows]
            require(all(type(v) is int and v >= 0 for v in values) and sum(values) == total[metric], metric+" "+n)
    return flat


def paired(doc, rows, n, first):
    changes = doc["against_pinion"][n]
    for group, field, key in (("colour", "gone", "gone"), ("colour", "added", "added"),
                              ("colour", "both", "shared"), ("energy", "lower", "lower"),
                              ("energy", "higher", "higher")):
        require(sum(sum(r["changes"][n]["pinion"][group][field]) for r in rows) == changes[key],
                "Aynı adresteki fark "+n)
    require(changes["gone"]+changes["shared"] == first["steps"]
            and changes["added"]+changes["shared"] == doc["totals"][n]["steps"]
            and changes["lower"]+changes["higher"] <= 3065400, "Hareket veya sıçrama kapsamı")
    return changes


def braking(doc, names=BRAKE):
    require(doc["strength"] == 3. and doc["reference"] == "heddle" and len(doc["records"]) == 8,
            "Fren koşulları")
    totals = doc["totals"]["all"]
    for tag, count, stable in (("braking", 75416, 18756), ("dark_same", 46752, 11540)):
        base = totals[tag]["heddle"]
        for n in names:
            row = totals[tag][n]
            require(row["n"] == count and row["scene_stable"] == stable and row["scene_jump"] <= stable,
                    "Fren paydası")
            for k in ("energy", "n", "scene_stable", "scene_jump", "scene_gone", "scene_added", "also_clean"):
                require(sum(r["groups"][tag][n][k] for r in doc["records"].values()) == row[k], "Fren toplamı")
            require(row["scene_jump"] == base["scene_jump"] + row["scene_added"]-row["scene_gone"],
                    "Fren sıçramaları")
    return {n: totals["dark_same"][n] for n in names}


def drift(doc):
    require(doc["strength"] == 3. and doc["traces_verified"] and doc["reference"] == "V3"
            and doc["candidate"] == "pinion" and doc["frames"] == 6912, "Drift kimliği")
    d = doc["overall"]
    flat = doc["records"]
    require(d["conditions"] == len(flat) == 12 and d["n"] == sum(r["n"] for r in flat.values()) == 196824,
            "Drift kapsamı")
    for n in ("V3", "pinion"):
        item = d["methods"][n]
        means = weighted(list(flat.values()), n)
        require(all(math.isclose(means[k], item["means"][k], rel_tol=1e-12) for k in KEYS), "Drift ortalamaları")
        for key in ("halo", "scene_colour"):
            require(sum(r["values"][n]["new"][key] for r in flat.values()) == item["new"][key], "Drift olayları")
    lost = [k for k, r in flat.items() if r["values"]["pinion"]["means"]["temporal"] >
            r["values"]["V3"]["means"]["temporal"]]
    require(lost == d["methods"]["pinion"]["loss_cases"] == ["alt/"+mode+"/early" for mode in MODES],
            "Drift duruşu")
    for k in lost:
        v = flat[k]["values"]
        for phase in ("moving", "stop", "after"):
            ref, trial = [v[n]["windows"][phase]["means"]["temporal"] for n in ("V3", "pinion")]
            require(trial < ref if phase == "stop" else trial > ref, "Duruş ayrımı "+k)
    return dict(records=flat, totals=d["methods"], lost=lost)


def gather(preview=False, mast_sha=None):
    hashes, pins, methods, cases = {}, {}, {}, {}

    def verify(path, expected):
        if path not in hashes:
            with path.open("rb") as f:
                h = sha256()
                for chunk in iter(lambda: f.read(1024*1024), b""):
                    h.update(chunk)
                hashes[path] = h.hexdigest()
        require(hashes[path] == expected, str(path)+" SHA-256")

    def load(k):
        raw = (E/(k+".json")).read_bytes()
        pins[k] = sha256(raw).hexdigest()
        if k in PINS:
            require(pins[k] == PINS[k], k+" SHA-256")
        if k == "mast35_review" and mast_sha is not None:
            require(pins[k] == mast_sha, "35. tur SHA-256")
        return json.loads(raw)

    if not preview:
        require((E/"mast35_review.json").is_file(), "35. tur bekleniyor. Yalnız scratch altında --preview kullanılabilir.")
    for family, names in SUITES.items():
        if preview and family == "mast35":
            continue
        doc, partial = load(family+"_review"), load(family+"_44")
        for source in (doc, partial):
            require("evidence/"+family+"stats.json" in source["sources"], "Alan denetimi")
            for p, pin in source["sources"].items():
                verify(D/p, pin)
        rows = check_suite(doc, partial, names)
        if not cases:
            methods["V3"] = dict(**doc["totals"]["V3"], turn="V3")
            cases = {k: dict(n=r["n"], values={"V3": r["values"]["V3"]}) for k, r in rows.items()}
        require(tuple(cases) == tuple(rows), "Koşul sırası")
        for tag, row in rows.items():
            require(row["n"] == cases[tag]["n"] and row["values"]["V3"] == cases[tag]["values"]["V3"],
                    "V3 kontrolü "+tag)
            cases[tag]["values"].update({n: row["values"][n] for n in names})
        for n in names:
            peak = max((g["results"][n]["worst_step"]["pixel"] for g in doc["groups"].values()),
                       key=lambda y: y["delta"])
            require(peak["scores"][n] == peak["delta"], "Piksel tepesi")
            changes = None if n == "pinion" else paired(doc, rows.values(), n, methods["pinion"])
            methods[n] = dict(**doc["totals"][n], turn=family[-2:], peak=peak, pair=changes)
    brake = load("rudder34brake")
    if not preview:
        recent=load("mast35brake")
        verify(D/"brakecheck35.py",recent["extension"])
        for subset, rows in brake["totals"]["all"].items():
            for method, values in rows.items():
                require(recent["totals"]["all"][subset][method]==values,"Fren tekrarı "+method)
        brake=recent
    verify(D/"brakecheck34.py", brake["script"])
    verify(E/"harbor28_input.json", brake["input"])
    for tag, row in brake["source"].items():
        for k in ("record", "score"):
            verify(E/("harbor"+tag+"_"+k+".json"), row[k])
    cut = None
    if not preview:
        import cutread35
        cut=load("cut34_review")
        require(cut == cutread35.review(E/"cut34_score.json",PINS["cut34_score"]),"Cut puan ve kayıt")
        verify(E/"cut34_record.json",cut["record_sha256"])
        require(cut["candidate"]=="pawl" and cut["area"]==[214,118],"Cut kapsamı")
        for net in cut["records"].values():
            for k in ("V3","pawl"):
                require(net[k]["decay"]["last"]==1 and net[k]["decay"]["returns_in_stop"]==0,"Sönme zamanı")
    first = load("drift31_review")
    for key, pin in first["sha256"].items():
        verify(E/("drift31_"+key+".json"), pin)
    return dict(preview=preview, pins=pins, cut=cut, methods=methods, cases=cases, brake=braking(brake,BRAKE if preview else BRAKE+SUITES["mast35"]), drift=drift(first))


def export(data):
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
    writer.writerow(["Kapsam", "Grup", "Ağ", "Koşul", "Program", "Merkez", "Geçiş", "İz MAE",
                     "Dalga RMS", "Renk RMS", "V3 sabitken yeni renk sıçraması", "Yeni taşma işareti",
                     "V3 rengi sabit adım", "Fren enerjisi kod²", "Heddle’a göre giden", "Heddle’a göre yeni"])
    for group, items in (("52 koşul", data["cases"]), ("Drift ilk sınav", data["drift"]["records"])):
        for tag, row in items.items():
            kind, net, case = tag.split("/", 2) if group == "52 koşul" else ("drift", *tag.split("/", 1))
            for n, x in row["values"].items():
                if kind == "drift" and n not in ("pinion", "V3"):
                    continue
                event = (x["new"]["scene_colour"], x["new"]["halo"]) if kind == "drift" else (x["steps"], x["halo"])
                writer.writerow([group, GROUPS.get(kind, "Drift"), net, case, name(n), row["n"], 5*row["n"],
                                 *[str(x["means"][k]).replace(".", ",") for k in KEYS], *event, "", "", "", ""])
    for n, r in data["brake"].items():
        writer.writerow(["52 içinde alt grup", "Hareketli kamera", "İki ağ", "Koyu fren", name(n),
                         "", r["n"], "", "", "", r["scene_jump"], "", r["scene_stable"], r["energy"],
                         r["scene_gone"] if n != "V3" else "", r["scene_added"] if n != "V3" else ""])
    return "\ufeff"+out.getvalue()


STYLE = """
:root{--ink:#18333a;--mint:#b8f0d7;--teal:#00695b;--red:#9a3b1a;--rule:#d6e1df}
*{box-sizing:border-box}
body{margin:0;background:#f3f5f1;color:var(--ink);font:16px/1.56 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1120px;margin:auto;padding:32px 24px}
header{padding:clamp(20px,4vw,44px);background:#103636;border-radius:20px;color:white}
section{background:white;border:1px solid var(--rule);border-radius:16px;padding:clamp(18px,3vw,32px);margin-top:18px}
h1,h2,h3{letter-spacing:-.035em;line-height:1.17;margin:.4em 0}
h1{font-size:clamp(32px,5vw,50px)}h2{font-size:clamp(24px,3vw,32px)}h3{font-size:20px}
p{max-width:86ch;margin:12px 0}
header p{color:#e7f8f3;font-size:1.08rem}
.eyebrow{font-size:12px;text-transform:uppercase;letter-spacing:.12em;font-weight:750;color:var(--teal)}
header .eyebrow,header strong{color:var(--mint)}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-top:24px}
.metric{border:1px solid #477270;background:#1b4746;padding:16px;border-radius:12px}
.metric>strong{display:block;font-weight:650;font-size:clamp(28px,3vw,36px);line-height:1.35}
.metric small{display:block;color:#d1eee8}.metric span{font-size:14px}
.track{height:5px;background:#467373;border-radius:6px;margin:8px 0 12px}
.track i{height:100%;display:block;border-radius:6px;background:var(--mint)}
.note,small,footer{font-size:14px;color:#4b6467}
.warn{padding:14px 18px;margin-top:18px;background:#fff4e7;color:#75371e;border-left:4px solid #cb642a;border-radius:4px}
.warn p{margin:0}
.scroll{max-width:100%;overflow:auto;margin:18px 0;border:1px solid var(--rule);border-radius:10px}
table{width:100%;border-collapse:separate;border-spacing:0;font-size:14px}
td,th{text-align:right;padding:10px 12px;white-space:nowrap;border-bottom:1px solid var(--rule)}
tr:last-child td,tr:last-child th[scope=row]{border-bottom:0}
th[scope=col]{color:#305157;font-size:13px;background:#f2f6f6}
tr>:first-child{text-align:left;position:sticky;left:0;background:white;box-shadow:1px 0 var(--rule)}
tbody tr:hover>*{background:#f3faf6}
tr.fresh>*{background:#e5f5ed}
.up{color:var(--red)}.down{color:var(--teal)}
details{margin-top:16px;padding:12px 0;border-top:1px solid var(--rule)}
summary{cursor:pointer;font-weight:670;color:var(--teal)}
.selectline{display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin-top:24px}
select{padding:8px 24px 8px 12px;background:#f0fff7;border-radius:8px;border:0;font:inherit;color:#123737;font-weight:650}
footer{padding:22px 8px}footer a{color:var(--teal);text-underline-offset:3px}code{font-size:12px;overflow-wrap:anywhere}
li{margin-bottom:5px}
@media(max-width:670px){main{padding:10px}header,section{border-radius:12px}.grid{grid-template-columns:1fr;gap:8px}
.metric{display:grid;grid-template-columns:1fr auto;align-items:center;padding:11px 14px}.metric strong{font-size:24px;grid-row:1/3;grid-column:2}
.metric small{font-size:12px}.track{display:none}table{font-size:13px}td,th{padding:9px}.scroll{margin:12px 0}ol{padding-left:20px}}
@media print{body,header,section,.metric{background:white;color:black}main,section,header{padding:4px}header strong,header p,.metric small{color:black}
.scroll{overflow:visible}table{font-size:10px}td,th{padding:5px}details,select,.track{display:none}tr{break-inside:avoid}h2{break-after:avoid}}
"""


def table(headers, rows, label, highlight=()):
    def line(row, head=False):
        style = ' class="fresh"' if not head and row[0] in highlight else ""
        cells = []
        for i, text in enumerate(row):
            content = escape(str(text))
            if head:
                cells.append(f'<th scope="col">{content}</th>')
            elif not i:
                cells.append(f'<th scope="row">{content}</th>')
            else:
                cells.append(f"<td>{content}</td>")
        return f"<tr{style}>"+"".join(cells)+"</tr>"
    return (f'<div class="scroll" role="region" aria-label="{escape(label)}" tabindex="0"><table>'
            f'<thead>{line(headers, True)}</thead><tbody>'+''.join(line(row) for row in rows)+"</tbody></table></div>")


def render(data):
    draft = data["preview"]
    methods = data["methods"]
    base = methods["V3"]["means"]
    current = "rudder34" if draft else "mast35"
    active = SUITES[current]
    labels = ["İz hatası", "Dalgalanma", "Renk hatası"]
    highlights = [name(k) for k in active]
    turns = list(SUITES)
    order = [n for f in reversed(turns) for n in SUITES[f] if n in methods]
    options, chart, rows, movement = [], {}, [], []
    for n in order:
        row = methods[n]
        options.append(f'<option value="{n}">{name(n)}</option>')
        values = [percent(base[k], row["means"][k]) for k in KEYS]
        peak = row["peak"]
        rows.append([name(n), row["turn"], *values, number(row["steps"]), number(row["halo"]),
                     number(len(row["loss"])), number(peak["delta"])+" / "+number(peak["scores"]["V3"])])
        q = row["pair"]
        if q:
            movement.append([name(n), *[number(q[k]) for k in ("lower", "higher", "gone", "added")]])
        chart[n] = dict(values=values, widths=[max(0, min(100, 100*(1-row["means"][k]/base[k]))) for k in KEYS],
                        actual=[f'V3 {number(base[k],4)} → {name(n)} {number(row["means"][k],4)}' for k in KEYS],
                        story=(f'{name(n)} için 52 koşulda en az bir ortalama hatanın arttığı koşul sayısı {len(row["loss"])}. '
                               if row["loss"] else f'{name(n)} ile 52 koşulda üç hata ortalamasından hiçbiri V3’ü geçmedi. ')+
                              f'V3’te renk sabitken {number(row["steps"])} yeni renk sıçraması görüldü. '
                              f'Yeni taşma işareti sayısı {number(row["halo"])}.')
    first = chart[active[0]]
    tiles = "".join(f'<div class="metric"><span>{label} azalması</span>'
                    f'<strong>{first["values"][j]}</strong><div class="track">'
                    f'<i style="width:{first["widths"][j]:.3f}%"></i></div><small>{first["actual"][j]}</small></div>'
                    for j, label in enumerate(labels))
    summary = table(["Yöntem", "Tur", "İz ↓", "Dalga ↓", "Renk ↓", "Sıçrama", "Taşma", "Kayıp / 52", "Tepe / V3"],
                    rows, "Geliştirme ölçümleri", highlights)
    changes = table(["Yöntem", "İyileşen geçiş", "Kötüleşen geçiş", "Giden sıçrama", "Yeni sıçrama"],
                    movement, "Pinion ile aynı adres karşılaştırması", highlights)
    categories = []
    for g, title in GROUPS.items():
        group = [v for k, v in data["cases"].items() if k.startswith(g+"/")]
        categories.append([title, len(group), number(sum(r["n"] for r in group)),
                           *[number(sum(r["values"][n]["steps"] for r in group)) for n in active]])
    speakers = table(["Grup", "Koşul", "Merkez", *highlights], categories, "Son üç yöntemde sıçrama dağılımı")
    brake = data["brake"]
    dark = []
    for n in brake:
        z = brake[n]
        dark.append([name(n), number(z["energy"]), number(z["scene_jump"]) if n != "V3" else "—",
                     *[number(z[k]) if n not in BRAKE[:2] else "—" for k in ("scene_gone", "scene_added")]])
    stops = table(["Yöntem", "Enerji · kod²", "Sıçrama", "Giden", "Yeni"], dark, "Koyu fren")
    drift_data = data["drift"]
    d = drift_data["totals"]
    drift_rows = [[name(n), *[number(d[n]["means"][k], 5) for k in KEYS],
                   *[number(d[n]["new"][k]) if n != "V3" else "—" for k in ("scene_colour", "halo")]]
                  for n in ("V3", "pinion")]
    other = table(["Yöntem", "İz MAE", "Dalga RMS", "Renk RMS", "Sıçrama", "Taşma"], drift_rows,
                  "İlk Drift sınavı")
    losses = []
    for tag in drift_data["lost"]:
        item = drift_data["records"][tag]["values"]
        a, b = [item[n]["means"]["temporal"] for n in ("V3", "pinion")]
        losses.append([MODES[tag.split("/")[1]], number(a, 5), number(b, 5), "%"+number(100*(b/a-1), 2)])
    modes = table(["Kılavuz", "V3", "Pinion", "Dalga artışı"], losses, "İkinci ağ erken duruş")
    section=""
    if not draft:
        motion=[]
        for label,net in data["cut"]["records"].items():
            v=net["V3"]["b_a"]["all"]
            c=net["pawl"]["b_a"]["all"]
            def change(k):
                rate=100*(c[k]/v[k]-1)
                return "%"+number(abs(rate),2)+(" artış" if rate>0 else " azalma")
            motion.append([label,number(v["mae"],6),number(c["mae"],6),change("mae"),change("temporal"),
                           change("chroma")])
        motion=table(["Vekil ağ","V3 MAE","Pawl MAE","İz","Dalga","Renk"],motion,"Geçmiş renk farkı")
        section=f"""<section><div class="eyebrow">04 &nbsp; Cut · Bağımsız sahne geçişi</div>
<h2>Eski sahnenin izi iki kare kaldı</h2>
<p>Farklı renklerden gelen iki akışa aynı 128 kareyi gösterdik. Pawl ve V3’te üçüncü kareden
itibaren iki akışın renkleri eşleşti. İlk iki karede eski görüntünün etkisi ağlara göre ters yönde değişti.</p>
{motion}
<p class="note">Her satırda yalnız Pawl, V3 ile karşılaştırılıyor. 6.144 kare ve 6.184 ağ çağrısı
iki vekil ağı, dört yöntemi ve tekrar denetimini içerir. İlk ağda günlük okuma hatası düzeltildi.
İki puan hesabı aynı sonucu verdi. <a href="{LINK}/CUT35.md">Yerel kayıplar ve yöntem</a></p></section>"""
    pins = "".join(f'<p><a href="{LINK}/evidence/{k}.json">{k}.json</a><br><code>{h}</code></p>'
                   for k, h in data["pins"].items() if not k.endswith("_44"))
    status = "Ön izleme · 35. tur bekleniyor" if draft else "35. tur · Karar özeti"
    lead = ("Ön izleme 34. turdaki fren denemelerine kadar uzanıyor." if draft else
            "Mast, Davit ve Cleat aynı sahnelerde ayrı ayrı çalıştırıldı. Her satır tek bir programın sonucudur.")
    latest = methods[active[0]]["pair"]
    lead += (f' {name(active[0])} ile Pinion’a göre {number(latest["lower"])} geçişte hareket hatası azaldı, '
             f'{number(latest["higher"])} geçişte arttı.')
    return f"""<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sade V4 · {status}</title><style>{STYLE}</style></head><body><main>
<header><div class="eyebrow">Sade V4 &nbsp; / &nbsp; Güç 3,00 &nbsp; / &nbsp; {status}</div>
<h1>V3 kullanımda kalıyor</h1>
<p>Ortalama hatalar azaldı. Bazı piksellerde renk hâlâ sıçrıyor ve parlaklık çevredeki değerlerin dışına taşıyor.
<strong>Kararlı test paketi için güvenilir bir tarih yok.</strong></p>
<div class="selectline"><label for="method">52 geliştirme koşulunda V3 ile karşılaştır</label>
<select id="method">{''.join(options)}</select></div>
<div class="grid">{tiles}</div><p id="story" aria-live="polite">{first['story']}</p>
</header>
<section><div class="eyebrow">01 &nbsp; Geliştirme · Yazılımsal Vulkan</div>
<h2>Ortalama kazanç ve yerel kayıp</h2>
<p>{lead} İki vekil ağda 613.080 açılma merkezi ve 3.065.400 geçiş incelendi. Yüzdeler V3’e göre hata azalmasıdır.
Son üç yöntem yeşille işaretlendi.</p>
{summary}
<p class="note">Kayıp, en az bir hata ortalamasının V3’ü geçtiği koşul sayısıdır. Tepe sütunu yöntemin en yüksek
tek piksel hareket hatasını ve aynı anda aynı pikselde V3’ün değerini gösterir. Birim kod².</p>
<p><b>Renk sıçraması</b> sayımında V3’te R−G ve B−G sabitken yöntemde bunlardan en az biri bir koddan fazla değişir.
<b>Taşma</b> sayımında parlaklık, yöntemin örtücüsüz eşindeki 3×3 komşuluğun aralığını bir koddan fazla aşar ve
V3 aynı sınırı aşmaz. Bu işaretlerin her biri oyunda görünür bir hata anlamına gelmez.</p>
<details><summary>Pinion’a göre hangi geçişler iyileşti, hangileri kötüleşti?</summary>
<p>Aynı yer ve zamandaki hareket hatası enerjileri karşılaştırıldı. Renk sıçraması sütunları Pinion’dan
bu yönteme geçildiğinde ortadan kalkan ve yeni oluşan olayları ayrı sayar.</p>{changes}</details>
<details><summary>Son üç yöntemin sıçramaları hangi sahnelerde?</summary>{speakers}</details>
</section>
<section><div class="eyebrow">02 &nbsp; Fren denemeleri · 52 koşulun içinden</div>
<h2>Koyu zeminde frenleme</h2>
<p>Aynı giriş renginin korunduğu 46.752 fren adımında Tiller’ın hareket hatası enerjisi V3’e göre
<b>{percent(brake['V3']['energy'],brake['tiller']['energy'],2)} azaldı.</b>
Heddle’a göre 485 sıçrama giderilirken 2.433 yeni sıçrama oluştu.</p>
{'' if draft else '<p>35. turda Davit’in koyu fren enerjisi V3’ten %4,11 yüksek kaldı. Cleat bütün fren adımlarında daha az hata üretse de koyu alt kümede Davit’e göre 16 fazla sıçrama var.</p>'}
{stops}
<p class="note">Enerji ardışık iki karedeki RGB hata değişiminin kareleri toplamıdır. Sıçramalar yalnız V3’te renk
bileşenlerinin sabit kaldığı 11.540 geçişte sayıldı. Giden ve yeni sütunlarının karşılığı Heddle’dır.</p>
</section>
<section><div class="eyebrow">03 &nbsp; Drift · İlk bağımsız sınav</div>
<h2>Pinion 12 koşulun 3’ünde daha çok dalgalandı</h2>
<p>İlk açılışta seçilen tek aday Pinion’dı. 196.824 merkezde iz ve renk ortalamaları her koşulda V3’ün
altında kaldı. İkinci ağdaki erken duruş dizisinde, doğru hareket vektörüyle bile dalgalanma arttı.</p>
{other}{modes}
<p class="note">İkinci tablo erken duruş dizisinin tamamını kapsar. İlk duruşa girişte üç kılavuzun da dalga hatası
azaldı. Hareket sırasındaki ve sonraki durağan adımlardaki kayıplar sürdü. Drift, yukarıdaki 52 koşula eklenmedi.
Buradaki ilk sonuçlar yalnız Pinion’a aittir. Daha sonraki tekrarlar geliştirme verisidir.</p>
</section>
{section}
<section><div class="eyebrow">Kalan doğrulamalar</div>
<h2>Test paketi için ne gerekiyor?</h2>
<ol><li>Tek bir adayla sıçrama, taşma ve yerel hareket kayıplarını giderip yeni sahnelerde doğrulamak.</li>
<li>Gerçek NVIDIA görüntüleriyle renk, malzeme, ince ayrıntı ve etki gücünü karşılaştırmak.</li>
<li>RX 9070 XT üzerinde oyun içinde FPS, düşük yüzdelik FPS, kare süresi, giriş gecikmesi, takılma ve uzun oturum kararlılığını ölçmek.</li>
<li>Güç 2,00 ve 1,00 ayarlarını ayrıca sınamak.</li></ol>
<div class="warn"><p>Ölçümler CPU üzerinde çalışan Vulkan ve iki vekil ağdan geliyor. Gerçek kart performansı
ve gerekli deneme sayısı henüz bilinmiyor.</p></div>
</section>
<footer><b>Okuma kılavuzu</b> · Hata, her yöntemin örtücülü görüntüsüyle kendi örtücüsüz eşi arasındaki farktır.
İz için mutlak hatanın ortalaması (MAE), dalga için ardışık RGB hatası değişiminin, renk için R−G ve B−G hatasının
kareli ortalama kökü (RMS) kullanıldı. Koşullar merkez sayısıyla ağırlıklandırıldı.
<p><a href="{TITLE}.csv">Ayrıntılı CSV</a> · <a href="{LINK}/BRAKECHECK34.md">Fren hesabı</a> ·
<a href="{LINK}/DRIFT34.md">Drift kaydı</a> · <a href="{LINK}/durum35.py">Rapor kodu</a></p>
<details><summary>Kaynak kayıtlar ve SHA-256 özetleri</summary>{pins}</details></footer></main>
<script>
const values={json.dumps(chart, ensure_ascii=False, separators=(',', ':'))};
const picker=document.getElementById('method');
function update(){{
 const v=values[picker.value];
 document.querySelectorAll('.metric').forEach((tile,i)=>{{
  tile.querySelector('strong').textContent=v.values[i];
  tile.querySelector('small').textContent=v.actual[i];
  tile.querySelector('i').style.width=v.widths[i]+'%';
 }});
 document.getElementById('story').textContent=v.story;
}}
picker.addEventListener('change',update);update();
</script></body></html>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path, nargs="?", default=Path("/workspace"))
    p.add_argument("--preview", action="store_true")
    p.add_argument("--mast-sha")
    a = p.parse_args()
    root = a.root.resolve()
    require(root.is_dir() and not root.is_relative_to(D.parents[2]), "Depo dışı çıktı dizini")
    if a.preview:
        require(root.is_relative_to(Path("/workspace/scratch")) and a.mast_sha is None, "Ön izleme yalnız scratch içinde")
    data = gather(a.preview, a.mast_sha)
    outputs = {root/(TITLE+".html"): render(data).encode(), root/(TITLE+".csv"): export(data).encode()}
    for path, raw in outputs.items():
        require(not path.exists() or path.read_bytes() == raw, "Mevcut çıktı farklı "+str(path))
    for path, raw in outputs.items():
        if not path.exists():
            with path.open("xb") as out:
                out.write(raw)
        print(path, sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
