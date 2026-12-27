"""Tek Filament adayının bağımsız Fener sınavını kayıtlardan gösterir. Python 3.10+."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

D = Path(__file__).resolve().parent
TITLE = "Sade-V4-Filament-27"
DOCS = ("selection27", "rb26d_matrix", "lantern27_input", "lantern27_method", "lantern27_capture", "lantern27_score")
SOURCES = ("lanternview27.py", "test_lanternview27.py", "SELECTION27.md", "selection27.py", "crest26.py",
           "lantern27.py", "lanternrun27.py", "phaseveilscore.py", "replayblind26.py", "capture27.py")
PLAN = "b8838edba9490bdf2e90be9b4dee3063a082389e2feba373ce0b8ff803689c2f"
SCORE = "3c791a0978d016e7e2ac09c63088f62b7e53a081d7b9300729b8dcc649f2d601"
NETS = ("base","alt")
CASES = ("flare/fps30","flare/fps60","shadow/fps30","shadow/fps60")
F = "filament"
NAMES = ("V3","aspen","plum","variance","bridge","witness","echo",F)
SHOW = ("V3","echo",F)
SIGNS = ("mae","temporal","chroma")
HEAD = ("İz","Dalgalanma","Renk")
PEAKS = ("worst","worst_step","worst_chroma")
SIZE = ("pixel","patch","frame")
REGIONS = ("dark","line")


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def key(k):
    return "evidence/"+k+".json"


def development(plan, previous):
    rows = previous["results"][F]
    need(tuple(rows)==("orchard","camera","fringe") and
         [g["n"] for g in rows.values()]==[8,12,16],"geliştirme kapsamı")
    parts = []
    for g in rows.values():
        cols = [g[k]["percent"] for k in SIGNS]
        need(all(list(t)==list(cols[0]) and len(t)==g["n"] for t in cols),"geliştirme kümeleri")
        parts.extend(zip(*(t.values() for t in cols),strict=True))
    need(all(math.isfinite(v) for row in parts for v in row),"geliştirme yüzdeleri")
    rank = [sum(max(row)>0 for row in parts),sum(g["new"]["scene_colour"] for g in rows.values()),
            sum(g["new"]["halo"] for g in rows.values()),max(g["worst_step"]["pixel"]["delta"] for g in rows.values())]
    need(len(plan["rank"])==12 and min(plan["rank"],key=plan["rank"].get)==plan["name"]==F and
         rank==plan["rank"][F]==[0,10500,2111,1445],"Filament seçim ölçütü")
    return [(min(v),max(v)) for v in zip(*parts,strict=True)]


def steps(rec, name):
    out = []
    for k in ("step","colour"):
        any_ = rec["small_steps"][name][k+"_any"]
        counts = rec["jumps"][name]["scene"][k]
        large = counts["new"]
        need(len(any_)==len(large)==len(counts["stable"])==5 and
             all(0<=a<=b<=c<=rec["n"] for a,b,c in zip(large,any_,counts["stable"],strict=True)) and
             sum(large)==rec["regressions"][name]["new"]["scene_"+k],"adım ayrımı")
        out.extend((sum(any_)-sum(large),sum(large)))
    out.append(rec["regressions"][name]["new"]["halo"])
    return out


def detail(rec, name, region):
    d = [rec["detail"][a][region] for a in "xy"]
    result = [sum(t["pairs"] for t in d)*6]
    for label in ("weaker","lost","reversed","new","added"):
        v = [p["stats"][name][label] for p in d]
        need(all(len(w)==6 and min(w)>=0 and max(w)<=p["pairs"] for w,p in zip(v,d,strict=True)),"kenar sayıları")
        result.append(sum(map(sum,v)))
    need(result[2]<=result[1] and result[-1]<=result[-2],"kenar altkümesi")
    return result


def validate_hit(hit, marker, size, ref):
    scores = hit["scores"]
    need(tuple(scores)==NAMES and 0<=hit["frame"]<20 and
         hit["delta"]==scores[F]-(scores[ref] if ref else 0),"uç nokta puanı")
    if size=="frame":
        need(hit["count"]>0 and hit["mean"]==hit["delta"]/hit["count"],"kare ortalaması")
    else:
        need(0<=hit["x"]<400 and 0<=hit["y"]<224 and (2 if marker=="worst_step" else 1)<=hit["age"]<=6,
             "piksel konumu")


def validate_record(r, spec, hashes):
    n = r["n"]
    need(n==spec["n"] and r["sha"]==hashes and tuple(hashes)==NAMES and r["patches"]>0,"adres bağı")
    for name in NAMES:
        s = r["scores"][name]["all"]
        vals = (sum(s["absolute"])/(18*n),(sum(s["movement"])/(15*n))**.5,(sum(s["chroma"])/(12*n))**.5)
        need(all(v==r["means"][name][k] and v>=0 for k,v in zip(SIGNS,vals,strict=True)),"iz veya RMS")
        for region in REGIONS:
            need(all(r["detail"][a][region]["pairs"]==spec["detail"][a][region]["n"] for a in "xy"),"çift sayısı")
            detail(r,name,region)
        steps(r,name)
    for ref in (None,"V3","echo"):
        data = r["peaks"][F] if ref is None else r["contrasts"][ref+"/"+F]
        for marker in PEAKS:
            for size in SIZE:
                validate_hit(data[marker][size],marker,size,ref)


def validate(files):
    plan,old,spec,methods,capture,score = (json.loads(files[key(k)]) for k in DOCS)
    need(sha(files[key("selection27")])==PLAN,"seçim kaydı")
    for name,pin in plan["sources"].items():
        if name in files:
            need(sha(files[name])==pin,"kaynak "+name)
    ranges = development(plan,old)
    need(spec["order"]==list(CASES) and spec["size"]==[400,224] and spec["paired_ages"]==6 and
         spec["frames"]==20 and spec["frames_per_method"]==160,"Fener girdisi")
    need(score["names"]==list(NAMES)==[r["name"] for r in methods] and score["methods"]==methods and
         score["manifest_sha256"]==plan["manifest"]==sha(files[key("lantern27_method")]),"aday dondurma")
    need(score["strength"]==3 and score["frames"]==160*2*len(methods) and
         score["record_sha256"]==sha(files[key("lantern27_capture")]),"yakalama bağı")
    for k in ("files","methods","manifest_sha256","host","prepared_sha256","sources"):
        need(score[k]==capture[k],"kayıt "+k)
    pre = {k:v for k,v in capture.items() if k not in ("prepared_sha256","files")}
    need(sha((json.dumps(pre,indent=2)+"\n").encode())==capture["prepared_sha256"],"hazırlık özeti")
    for name,pin in score["sources"].items():
        if name in files:
            need(sha(files[name])==pin,"ölçüm kaynağı "+name)
    need(score["sources"][key("lantern27_input")]==sha(files[key("lantern27_input")]) and
         spec["sha256"]["generator"]==sha(files["lantern27.py"]),"girdi kaydı")
    for m in methods:
        for name,pin in {"v.comp":m["source_sha256"],**m["spv_sha256"]}.items():
            need(capture["generated"]["methods/"+m["name"]+"/"+name]==pin,"derlenen yöntem "+m["name"])
    need(tuple(score["records"])==tuple(n+"/"+c for n in NETS for c in CASES),"koşul sırası")
    for net in NETS:
        for c in CASES:
            validate_record(score["records"][net+"/"+c],spec["cases"][c],capture["files"][net]["cases"][c])
        for row,a,b in zip(score["twins"][net]["lighting"],CASES[:2],CASES[2:],strict=True):
            x,y = (spec["cases"][k] for k in (a,b))
            need((row["left"],row["right"],row["n"])==(a,b,x["n"]) and
                 x["address_sha256"]==y["address_sha256"] and tuple(row["scores"])==NAMES,"ışık ikizleri")
            for m in SHOW:
                for signal in ("event","bare","residual"):
                    z = row["scores"][m][signal]
                    limit = 510 if signal=="residual" else 255
                    need(0<=z["peak"]<=limit and 0<=z["opponent_peak"]<=limit*2 and
                         len(z["mae_units"])==6 and all(0<=v<=3*x["n"]*z["peak"] for v in z["mae_units"]),"ışık farkı")
    need(sha(files[key("lantern27_score")])==SCORE,"dondurulmuş puan özeti")
    return score,ranges


def num(v, places=0):
    return f"{v:,.{places}f}".translate(str.maketrans(",.-",".,−"))


def change(a,b):
    if not b:
        return "—"
    x = (a/b-1)*100
    if not x:
        return "0,00"
    sign,style = ("+","up") if x>0 else ("−","down")
    text = "&lt;0,01" if abs(x)<.005 else num(abs(x),2)
    return f'<span class="{style}">{sign}{text}</span>'


def table(head,rows):
    tags = "".join(f"<th>{x}</th>" for x in head)
    body = "".join("<tr>"+"".join(f"<td>{v}</td>" for v in row)+"</tr>" for row in rows)
    return f'<div class="scroll"><table><thead><tr>{tags}</tr></thead><tbody>{body}</tbody></table></div>'


def label(tag):
    net,light,hz = tag.split("/")
    return ("A" if net=="base" else "B")+" · "+("Parlama" if light=="flare" else "Gölge")+" · "+hz[-2:]+" Hz"


def name(m):
    return "V3" if m=="V3" else m.capitalize()


def counts(records,m,region=None):
    rows = [steps(r,m) if not region else detail(r,m,region) for r in records.values()]
    return [num(sum(v)) for v in zip(*rows,strict=True)]


def local(records,ref):
    for marker,title in zip(PEAKS,HEAD,strict=True):
        def get(r):
            return r["contrasts"][ref+"/"+F][marker] if ref else r["peaks"][F][marker]
        for size,word in zip(SIZE,("Piksel","5×5 yama","Kare"),strict=True):
            hits = [(k,get(r)[size]) for k,r in records.items()]
            tag,h = max(hits,key=lambda p:p[1]["mean" if size=="frame" else "delta"])
            n = h["count"] if size=="frame" else 1
            pos = "Kare "+str(h["frame"])
            pos += " · "+(num(n)+" merkez" if size=="frame" else f'({h["x"]}, {h["y"]}) · Yaş {h["age"]}')
            fmt = lambda v:num(v/n,3 if size=="frame" else 0)
            yield [title+" · "+word,label(tag)+"<small>"+pos+"</small>",
                   *[fmt(h["scores"][m]) for m in SHOW],*([fmt(h["delta"])] if ref else [])]


def twins(score):
    for net in NETS:
        for t in score["twins"][net]["lighting"]:
            for m in SHOW:
                z = t["scores"][m]
                yield [("A" if net=="base" else "B")+" · "+t["left"][-2:]+" Hz",name(m),
                       *(num(sum(z[k]["mae_units"])/(18*t["n"]),4) for k in ("event","bare","residual")),
                       num(z["residual"]["peak"]),num(z["residual"]["opponent_peak"])]


STEP_HEAD = ["RGB = 1","RGB > 1","Renk = 1","Renk > 1","Taşma"]
DETAIL_HEAD = ["Çift × yaş","Zayıf","Kayıp","Ters","Yeni","V3’te yok"]
PEAK_HEAD = ["Ölçek","Koşul ve konum","V3","Echo","Filament"]
CSS = """
*{box-sizing:border-box}body{margin:0;background:#f5f6f4;color:#183239;font:15px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main,header>div{max-width:1080px;margin:auto;padding:26px}header{background:#123436;color:#fff}
header p{color:#def0ed;max-width:82ch}h1,h2,h3,p{margin:0}p+p{margin-top:8px}
h1{font-size:clamp(27px,4vw,42px);line-height:1.15;letter-spacing:-.04em;margin:16px 0 10px}
h2{font-size:21px;letter-spacing:-.03em}h3{font-size:15px;margin:16px 0 4px}
.top,nav{display:flex;flex-wrap:wrap;gap:10px 20px;font-size:13px}.top{justify-content:space-between}
.top b{color:#ade9da;letter-spacing:.11em}nav{margin-top:18px}a{color:#b2edd6;text-underline-offset:4px}
section,.cards>div{padding:19px;border:1px solid #d6dfdc;background:white;border-radius:14px;margin:0 0 16px}
section p,footer{font-size:14px;color:#465f65;margin-top:5px}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.cards strong{font-size:26px;letter-spacing:-.04em;display:block}.cards span{font-size:13px;color:#506767}
small{display:block;font-size:12px;color:#51656a;font-weight:400}.scroll{overflow-x:auto}
table{border-collapse:collapse;font-size:14px;width:100%;margin:12px 0}td,th{text-align:right;padding:7px 8px;white-space:nowrap;border-bottom:1px solid #e1e8e6}
th{font-size:12px;color:#466169;background:#f2f6f4}td:first-child,th:first-child{text-align:left}tr:hover{background:#fff9e9}
.up,.down{border-radius:4px;padding:3px 6px;font-weight:650}.up{color:#ac3822;background:#ffefe8}.down{color:#00684d;background:#e8f6ef}
summary{cursor:pointer;font-size:15px;font-weight:650;color:#254e53;padding:10px 0}details{border-top:1px solid #dde7e5;margin-top:6px}
summary:hover{color:#087758}summary:focus-visible{outline:3px solid #dd9b3b}code{word-break:break-all;font-size:12px}
#prior{background:#f0f1eb}.alert{border-left:4px solid #dd7d4b;padding-left:11px}
@media(max-width:650px){main,header>div{padding:13px}section,.cards>div{padding:12px}.cards{gap:5px}.cards>div{padding:9px 6px;font-size:12px}.cards strong{font-size:19px}.cards span{font-size:11px}td,th{font-size:12px;padding:7px 4px}table{margin:8px 0}h2{font-size:18px}small{font-size:11px}}
@media print{header{background:white;color:black}nav{display:none}header p,.top b{color:#123436}section{break-inside:avoid}td,th{font-size:11px}summary{display:none}}
"""


def render(score,ranges):
    records = score["records"]
    loss = [sum(r["means"][F][k]>r["means"]["V3"][k] for r in records.values()) for k in SIGNS]
    wins = [sum(r["means"][F][k]<r["means"]["V3"][k] for r in records.values()) for k in SIGNS]
    totals = counts(records,F)
    bad = sum(steps(r,F)[3]>0 for r in records.values())
    others = sum(all(r["means"][m][k]<r["means"]["V3"][k] for r in records.values() for k in SIGNS)
                 for m in NAMES[1:-1])
    verdict = "Tek bir yeni renk sıçraması bile eleme nedeni olduğu için Filament bu koşulu geçemedi." if bad else "Bu tek ölçü sürüm kararı için yeterli değildir."
    text = [f"""<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Sade V4 · Filament ve Fener sınavı</title><style>{CSS}</style></head><body>
<header><div><div class="top"><b>SADE V4　/　27. SERİ</b><span>Güç 3,00　·　V3 kullanımda</span></div>
<h1>Filament’in parlama ve gölge sınavı</h1>
<p>Önceden ayrılan sekiz koşulda tek yeni aday Filament’ti. V3’ün renk farkı sabitken {bad} koşulda toplam <b>{totals[3]} yeni renk adımı</b> bir kodu aştı. Ayrıca <b>{totals[4]} yeni taşma işareti</b> görüldü. {verdict}</p>
<nav><a href="#mean">Sekiz koşul</a><a href="#jumps">Adımlar</a><a href="#local">Yerel hata</a><a href="#edges">Ayrıntı</a><a href="#twins">Işık çiftleri</a><a href="#prior">Önceki 36</a></nav></div></header>
<main><div class="cards">"""]
    for i,t in enumerate(HEAD):
        text.append(f'<div><b>{t}</b><strong>{wins[i]} / 8</strong><span>koşulda daha az hata<br>{loss[i]} artış · {8-wins[i]-loss[i]} eşit</span></div>')
    text.append(f"""</div><section id="mean"><h2>Filament’in V3’e göre hata değişimi (%)</h2>
<p class="alert">Filament ile birlikte {others} eski kontrol de sekiz koşulda üç ortalama hatayı düşürdü. Bu ortalamalar yerel kayıpları gizleyebilir.</p>
<p>Eksi değer daha düşük hata gösterir. A ve B iki vekil ağı, 30 ve 60 Hz hareketin örnekleme hızını belirtir. Her koşulda 400×224 piksel ve 20 karelik olay ile örtücüsüz eş aynı ışığı alır.</p>""")
    text.append(table(["Koşul",*HEAD],([label(tag),*[change(r["means"][F][k],r["means"]["V3"][k]) for k in SIGNS]]
                                       for tag,r in records.items())))
    text.append("""<p>İz, altı açık karede olay ile temiz eş arasındaki ortalama mutlak RGB hatasıdır. Dalgalanma bu işaretli farkın ardışık değişimlerini, renk ise R−G ve B−G hatalarını ölçer. İkisinde de kareler ortalamasının karekökü alınır.</p>""")
    text.append("<details><summary>V3, Echo ve Filament’in koşul başına hataları</summary>")
    text.append(table(["Koşul","Yöntem",*HEAD],([label(tag),name(m),*[num(r["means"][m][k],5) for k in SIGNS]]
                  for tag,r in records.items() for m in SHOW)))
    text.append("</details></section><section id='jumps'><h2>V3 sabitken yeni adımlar</h2><p>Olay çıktısında tek kodluk değişimler ve daha büyükleri ayrı sayılır. RGB ve renk adımları kesişebilir.</p>")
    text.append(table(["Yöntem",*STEP_HEAD],([name(m),*counts(records,m)] for m in SHOW)))
    text.append("<details><summary>Tek aday ve altı eski kontrolün adım toplamları</summary>")
    text.append(table(["Yöntem",*STEP_HEAD],([name(m),*counts(records,m)] for m in NAMES[1:])))
    text.append("</details><p>Taşma, parlaklığın temiz eşin 3×3 aralığını bir koddan fazla aştığı ve V3’te bu aşımın olmadığı merkezleri sayar.</p><details><summary>Koşula göre yeni adımlar</summary>")
    text.append(table(["Koşul","Yöntem",*STEP_HEAD],([label(t),name(m),*map(num,steps(r,m))] for t,r in records.items() for m in ("echo",F))))
    text.append("""</details></section><section id="local"><h2>En büyük yerel farklar</h2>
<p>Her ölçekte Filament hatasının V3 hatasını en çok aştığı konum aranır. Üç yöntem de aynı yerde gösterilir. Son sütun Filament eksi V3’tür. Negatifse o ölçekte artış yoktur.</p>""")
    text.append(table([*PEAK_HEAD,"Fark"],local(records,"V3")))
    text.append("""<p>İz RGB mutlak değerlerinin toplamıdır (kod). Dalga ve renk ilgili bileşenlerin kareleri toplamıdır (kod²). Yama aynı anda açılan 25 merkezin toplamını, kare o anda izlenen merkezlerin ortalamasını verir. Kare numarası sıfırdan, açık yaş birden başlar.</p>
<details><summary>Filament’in kendi en yüksek hataları</summary>""")
    text.append(table(PEAK_HEAD,local(records,None)))
    text.append("</details><details><summary>Echo’ya göre en büyük yerel farklar</summary>")
    text.append(table([*PEAK_HEAD,"Fark"],local(records,"echo")))
    text.append("""</details></section><section id="edges"><h2>Koyu doku ve tek piksellik çizgi</h2>
<p>Aynı anda açılan yatay ve düşey komşu çiftleri altı yaşta sayılır. Koyu dokuda iki uç da karanlıkta, çizgi sınırında yalnız bir uç çizgidedir.</p>""")
    groups = (("dark","Koyu"),("line","Çizgi"))
    text.append(table(["Alan","Yöntem",*DETAIL_HEAD],([txt,name(m),*counts(records,m,k)] for k,txt in groups for m in SHOW)))
    text.append("""<p>Zayıf ve kayıp, yöntemin kendi temiz eşine göre küçülen ve sıfıra inen RGB farklarıdır. Kayıplar zayıflara dahildir. Ters, yönü dönen farkı gösterir. Yeni kenarda temiz eş düzdür. Son sütun bu kenarlardan V3’te yeni sayılmayanları verir.</p>
<details><summary>Koşula göre ayrıntı</summary>""")
    for k,title in groups:
        text.append("<h3>"+title+"</h3>"+table(["Koşul","Yöntem",*DETAIL_HEAD],([label(tag),name(m),*map(num,detail(r,m,k))]
                     for tag,r in records.items() for m in SHOW)))
    text.append("""</details></section><section id="twins"><h2>Parlama ve gölge eşleri</h2>
<p>Yalnız aynı ağ ve hızın eşleşen merkezleri karşılaştırılır. Olay ve eş sütunları doğal ışık değişimini de içerir. Kalıntı, iki ışık altında elde edilen işaretli olay−eş farklarının ortalama mutlak değişimidir.</p>""")
    text.append(table(["Ağ ve hız","Yöntem","Olay","Eş","Kalıntı","Tepe RGB","Tepe renk"],twins(score)))
    text.append("""<p>Son iki sütun aynı kalıntı değişiminin en büyük mutlak RGB kanalı ve karşıt renk bileşenidir. Bütün değerler RGB8 kodu cinsindendir.</p></section>
<section id="prior"><h2>Ayrı kıyas · 36 geliştirme koşulu</h2><p>Bu koşullar tek adayı seçmek için kullanıldı. Yukarıdaki sekiz sınava dahil edilmedi. Aralıklar Filament’in koşul ortalamalarındaki V3’e göre yüzde değişimidir.</p>""")
    text.append(table(HEAD,[[num(a,2)+" … "+num(b,2) for a,b in ranges]]))
    text.append(f"""<p class="alert">Bütün ortalamalar düşerken V3’te sabit renkler üzerinde bir kodu aşan 10.500 yeni renk adımı ve 2.111 yeni taşma işareti kaydedildi.</p></section>
<footer>Yazılımsal Vulkan kullanıldı. Fiziksel GPU, gerçek oyun performansı veya gecikme ölçülmedi. Filament yayımlanmadı. Açılır bölümler bağlantısız çalışır.
<details><summary>Ölçüm kaydını doğrulama</summary>Sekiz koşulda V3, Aspen, Plum, Variance, Bridge, Witness ve Echo kontrol olarak çalıştı. Ana tablolarda V3 ve Echo gösterilir. Arşivi açıp <code>python3 -B lanternview27.py --check-files .</code> komutunu çalıştırın. ZIP içindeki OKU.txt kapsamı açıklar.
<p>Yakalama SHA-256<br><code>{score["record_sha256"]}</code></p>
<p>Yöntem listesi SHA-256<br><code>{score["manifest_sha256"]}</code></p><p>Puan kaydı SHA-256<br><code>{SCORE}</code></p></details></footer></main></body></html>""")
    return "".join(text).encode()


GUIDE = """Sade V4 · Filament · 27. seri
=============================

Sade-V4-Filament-27.html dosyasını tarayıcınızda açın. Ağ veya JavaScript gerekmez.
Sekiz yeni koşul ile seçimde kullanılan 36 koşulu ayrı değerlendirin. İlk tabloda
negatif yüzdeler daha az hatayı gösterir. Küçük ekranlarda geniş tabloları yana
kaydırabilirsiniz. Ek tabloları başlıklarından açın.

Arşivi çıkardığınız dizinde Python 3.10+ ve standart kütüphane yeterlidir.

python3 -B lanternview27.py --check-files .
python3 -B -m unittest test_lanternview27

İlk komut dosya özetlerini ve ölçüm bağlarını doğrular, HTML metnini yeniden hesaplar.
İkinci komut sınama örneklerini çalıştırır. Yeni bir kopya üretmek ve kontrol etmek için

python3 -B lanternview27.py --write yeni
python3 -B lanternview27.py --check yeni

selection27 ve rb26d_matrix aday seçimini ve önceki geliştirme koşullarını içerir.
lantern27_input ve lantern27_method dondurulan girdiyi ve yöntemleri, lantern27_capture
ve lantern27_score yakalama kimliğini ve puanları verir. Kayıtlardaki eski çalışma
dizinlerine erişim gerekmez. lanternview27.py ve test_lanternview27.py bağımsız
çalışır. Diğer kaynaklar yöntemi ve ölçüm usulünü incelemek içindir. Bu özet paketinde
ham RGB8, ikililer, ağlar ve tam depo bağımlılıkları yoktur. Kontrol işlemi Vulkan
yakalamalarını yeniden çalıştırmaz. SHA256SUMS dosyası bütünlüğü denetler, imza değildir.
"""


def payload():
    files = {k:(D/k).read_bytes() for k in (*SOURCES,*map(key,DOCS))}
    html = render(*validate(files))
    files = {TITLE+".html":html,"OKU.txt":GUIDE.encode(),**files}
    files["SHA256SUMS"] = "".join(sha(data)+"  "+k+"\n" for k,data in files.items()).encode()
    return files


def archive(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data,"w") as z:
        for k,v in files.items():
            z.writestr(zipfile.ZipInfo(k),v,compress_type=zipfile.ZIP_DEFLATED,compresslevel=8)
    return data.getvalue()


def audit(data, files):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        need(z.namelist()==list(files) and z.testzip() is None,"arşiv dosya listesi")
        for k,v in files.items():
            need(z.read(k)==v,"arşiv içeriği "+k)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    opt = cli.add_mutually_exclusive_group(required=True)
    for flag in ("--write","--check","--check-files"):
        opt.add_argument(flag,type=Path)
    args = cli.parse_args()
    root = args.write or args.check or args.check_files
    files = payload()
    html = TITLE+".html"
    target = root/(TITLE+".zip")
    if args.write:
        data = archive(files)
        audit(data,files)
        root.mkdir(parents=True,exist_ok=True)
        (root/html).write_bytes(files[html])
        target.write_bytes(data)
    if args.check_files:
        for k,v in files.items():
            need((root/k).read_bytes()==v,"çıkarılan dosya "+k)
    else:
        audit(target.read_bytes(),files)
        print(target,sha(target.read_bytes()))
    need((root/html).read_bytes()==files[html],"rapor değişti")
    print(root/html,sha(files[html]))


if __name__=="__main__":
    main()
