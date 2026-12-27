"""Tek dosyalı, çevrimdışı 26. seri raporu. Yalnız Python standart kütüphanesi gerekir."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import zipfile

D = Path(__file__).resolve().parent
TITLE = "Sade-V4-Ozet-26"
MATRICES = ("rb26b", "rb26c", "rb26d", "rb26e", "rb27a")
SETS = {"orchard": 8, "camera": 12, "fringe": 16}
FIELDS = ("mae", "temporal", "chroma")
PEAKS = ("worst", "worst_step", "worst_chroma")
JUMPS = ("scene_step","scene_colour","control_step","control_colour","paired_step","paired_colour","area","edges","halo")
# Preserve the separately pinned JPEG result without distributing an additional dataset.
STILL_SHA = "7c6229751240ee53bcdc3e13b8a2da9c64f9988934931cd1e1afcf739c991ea7"
STILL = (7.6075191794219, 7.625223597140697, 4.065540143695358, 4.038699337284048, 195, 288)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked_still():
    path = D/"evidence/echostill26.json"
    if path.exists():
        data = path.read_bytes()
        require(sha(data) == STILL_SHA, "JPEG kaydı değişti")
        doc = json.loads(data)
        s = doc["test"]["stored"]
        require(tuple(s[k][q] for q in ("N1","N3") for k in ("V3","echo"))+
                (s["echo"]["worse"],s["echo"]["tiles"]) == STILL and doc["network_calls"] == 0
                and doc["valid"] and doc["strength"] == 3., "JPEG kapsamı")
    return STILL


def discover(root):
    files = {}
    for name in MATRICES:
        file = "evidence/"+name+"_matrix.json"
        if (root/file).is_file():
            files[file] = (root/file).read_bytes()
    require("evidence/rb26b_matrix.json" in files, "rb26b_matrix.json bulunamadı")
    return files


def compact(method, groups, ref):
    out = {}
    require(set(groups) == set(SETS), "Koşul kümeleri")
    for key, n in SETS.items():
        g = groups[key]
        tags = list(ref[key]["mae"]["percent"])
        require(g["n"] == len(tags) == n and 0 <= g["same_echo"] <= n, "Koşul sayısı")
        require(all(re.fullmatch(r"(base|alt)/[a-z0-9_]+/[a-z0-9_]+", tag) for tag in tags), "Koşul adı")
        for k in FIELDS:
            u = g[k]
            p = u["percent"]
            require(list(p) == tags and all(x is None or math.isfinite(x) and x >= -100 for x in p.values()),
                    "Yüzde veya koşul sırası")
            require(sum(u[z] for z in ("wins","ties","losses")) == n, "Sonuç sayısı")
            if all(x is not None for x in p.values()):
                require(sum(x < 0 for x in p.values()) == u["wins"] and
                        sum(x > 0 for x in p.values()) == u["losses"] and u["worst"] == max(p,key=p.get),
                        "Yüzde yönü")
                if method == "V3":
                    require(not any(p.values()), "V3 başlangıcı")
        jumps = g["new"] if method != "V3" else dict.fromkeys(JUMPS,0)
        require(set(jumps)==set(JUMPS) and all(type(x) is int and x>=0 for x in jumps.values()),"Adım sayısı")
        peaks = []
        for k in PEAKS:
            hits = {}
            for size in ("pixel","patch","frame"):
                h = g[k][size]
                scores = {a:h["scores"].get(a) for a in (method,"V3","echo")}
                require(h["tag"] in tags and scores[method] == h["delta"] and scores["V3"] is not None,
                        "Uç değer veya adres")
                if size=="frame":
                    require(h["count"]>0 and h["mean"]==h["delta"]/h["count"],"Kare ortalaması")
                hits[size] = {**h, "scores":scores}
            peaks.append(hits)
        out[key] = {"cases":{tag:[g[k]["percent"][tag] for k in FIELDS] for tag in tags},
                    "new":jumps,"same":g["same_echo"],"peaks":peaks}
    return out


def collect(files):
    methods, batches, provenance = {},{},{}
    for path,raw in files.items():
        doc = json.loads(raw)
        data = doc["results"]
        series = Path(path).stem.split("_")[0]
        require(list(data)[:2]==["V3","echo"] and len(data)==(8 if series=="rb26b" else 6 if series=="rb27a" else 5),"Yöntem sayısı")
        controls = {k:doc["sources"]["evidence/"+k+".json"] for k in ("fix26_old","fix26_camera","scoreblind26")}
        if provenance:
            require(controls == provenance, "Başvuru kaynakları değişti")
        provenance = controls
        for name, groups in data.items():
            require(name=="V3" or re.fullmatch("[a-z][a-z0-9_]*",name), "Yöntem adı")
            row = compact(name, groups, data["V3"])
            if name in methods:
                require((name in ("V3","echo") or (series=="rb27a" and name=="filament" and doc["sources"]["evidence/rb26d_matrix.json"]==sha(files["evidence/rb26d_matrix.json"]))) and methods[name]==row, "Yinelenen yöntem veya farklı kontrol")
            else:
                methods[name] = row
                batches[name] = series if name not in ("V3","echo") else "kontrol"
    return {"methods":methods, "series":batches, "sources":{k:sha(v) for k,v in files.items()}}


def pct(a, b):
    if a is None or b is None or b == -100:
        return None
    return (a-b)*100/(100+b)


def spreadsheet(data):
    out = io.StringIO(newline="")
    writer = csv.writer(out,delimiter=";",lineterminator="\r\n")
    writer.writerow(["Yöntem","Küme","Koşul"]+[f"{k} / {r} (%)" for r in ("V3","Echo")
                                               for k in ("İz","Dalgalanma","Renk")])
    for name, group in data["methods"].items():
        for key, part in group.items():
            echo = data["methods"]["echo"][key]["cases"]
            for tag,v in part["cases"].items():
                numbers = v + [pct(a,b) for a,b in zip(v,echo[tag],strict=True)]
                writer.writerow([name,key,tag]+["" if x is None else format(x,".12g").replace(".",",") for x in numbers])
    return out.getvalue().encode("utf-8-sig")


PAGE = r'''<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Sade V4 · 26. seri</title>
<style>
:root{--ink:#112937;--soft:#506571;--paper:#f4f6f8;--line:#dbe3e7;--down:#006852;--up:#ae3f25}
*{box-sizing:border-box}body{margin:0;background:var(--paper);font:15px/1.5 system-ui,sans-serif;color:var(--ink);font-variant-numeric:tabular-nums}
main,header>div{max-width:1160px;margin:auto;padding:24px}header{background:#112937;color:white}
header>div{padding-block:25px 30px}.row,nav,.choose{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.brand,small,label{font-size:12px;font-weight:700;letter-spacing:.04em}.brand{color:#90dfc7;letter-spacing:.16em}h1,h2,p{margin:0}h1{font-size:clamp(25px,3.5vw,38px);line-height:1.15;margin:14px 0 8px;letter-spacing:-.04em}
h2{font-size:18px;letter-spacing:-.025em}header p{color:#d1dfe4;max-width:83ch}.flag{border:1px solid #64818b;padding:4px 12px;border-radius:16px;font-size:13px}
nav{justify-content:flex-start;gap:16px;margin-top:18px}a{color:#adeddc;text-decoration:none;font-size:13px}a:hover{text-decoration:underline}
section,details{background:white;border:1px solid var(--line);border-radius:14px;margin:16px 0;padding:19px}
select,button{font:inherit;color:inherit;background:white;border:1px solid #b4c6cd;border-radius:8px;padding:8px 12px;cursor:pointer}
select{display:block;font-size:15px;font-weight:600;min-width:122px}button{font-size:14px;font-weight:600}button[aria-pressed=true]{background:var(--ink);border-color:var(--ink);color:white}button:hover,select:hover{border-color:#067159}
button:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid #f4a637}label{color:var(--soft)}.choose{justify-content:flex-start;gap:12px}.choose>div{margin-left:auto;align-self:flex-end;display:flex;gap:5px;flex-wrap:wrap}
.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:13px;margin-top:17px}.card{background:#fff;padding:13px 16px;border-radius:12px;border:1px solid var(--line)}
.card strong{font-size:22px}.bar{height:7px;border-radius:6px;overflow:hidden;display:flex;background:#dee5e7;margin:8px 0}.bar i{background:#23947e}.bar b{background:#ce593d;margin-left:auto}
.muted,section p,details p{color:var(--soft);font-size:13px}.grid{display:grid;grid-template-columns:minmax(0,1.12fr) minmax(0,1fr);gap:16px;align-items:start}.grid section{min-width:0}
table{border-collapse:collapse;width:100%;font-size:13px;margin:10px 0}td,th{text-align:right;padding:7px 6px;border-bottom:1px solid #e9eef1}
td:first-child,th:first-child{text-align:left}th{color:var(--soft);font-size:12px}tbody tr:hover{background:#f4f8fa}.y{color:var(--down)}.r{color:var(--up)}.num{white-space:nowrap;font-weight:650}.y.num{background:#eff9f5}.r.num{background:#fff1ec}
td small{display:block;color:var(--soft);letter-spacing:0;font-weight:400;line-height:1.3}.rule{border-top:1px solid var(--line);padding-top:16px;margin-top:16px}
summary{cursor:pointer;font-weight:650}details p{margin:9px 0}code{overflow-wrap:anywhere}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--paper);padding:10px;font-size:12px}#still{margin-top:0}
@media(max-width:860px){.grid{display:block}.choose>div{margin-left:0}.grid section{margin:12px 0}}
@media(max-width:580px){main,header>div{padding:15px}.cards{grid-template-columns:1fr;gap:6px}.card{padding:8px 12px}.card strong{font-size:16px}.card .bar{margin:5px 0;height:4px}section,details{padding:12px}td,th{padding:7px 3px;font-size:12px}td small{font-size:11px}button{font-size:12px;padding:8px}.choose{gap:7px}.choose>div{gap:4px}select{min-width:115px}nav{gap:12px}.flag{font-size:11px}}
</style></head><body>
<header><div><div class="row"><span class="brand">SADE V4　/　26–27. SERİ</span><span class="flag">V3 kullanımda · Güç 3,00</span></div>
<h1>36 koşulda görüntü hatası</h1>
<p>__SUMMARY__</p>
<nav><a href="#selection">Yöntem</a><a href="#cases">Koşullar</a><a href="#peaks">Uç değerler</a><a href="#steps">Adımlar</a><a href="#still">Sabit görüntü</a></nav></div></header>
<main>
<noscript>Tabloları göstermek için tarayıcıda JavaScript’i etkinleştirin. Dosya ağ bağlantısı kullanmaz.</noscript>
<div class="choose" id="selection"><label>Yöntem<select id="method"></select></label>
<label>Karşılaştırma<select id="base"><option value="V3">V3</option><option value="echo">Echo</option></select></label>
<div id="groups" role="group" aria-label="Koşul kümesi"><button data-key="orchard">Duvar · 8</button><button data-key="camera">İki örtücü · 12</button><button data-key="fringe">Saçak · 16</button></div></div>
<div id="summary" aria-live="polite"></div>
<div class="grid"><section id="cases"><h2 id="description"></h2>
<p>Yüzdeler seçilen başvuruya göre hata değişimidir. Eksi değer daha az hata gösterir.</p>
<table><thead><tr><th>Ağ ve koşul</th><th>İz</th><th>Dalga</th><th>Renk</th></tr></thead><tbody id="rows"></tbody></table><p id="same"></p>
<p class="rule">İz, olay ile temiz eş arasındaki ortalama mutlak RGB hatasıdır. Dalga bu hatanın işaretli değerindeki kareler arası değişimi, renk ise R−G ve B−G hatalarını ölçer. Son ikisinde kareler ortalamasının karekökü alınır. A ve B iki vekil ağı gösterir.</p></section>
<section><div class="row" id="peaks"><h2>En yüksek hatalar</h2><select id="metric" aria-label="Uç değer ölçüsü"><option value="1">Dalga</option><option value="0">İz</option><option value="2">Renk</option></select></div>
<table><thead><tr><th>Ölçek ve konum</th><th>Seçim</th><th>V3</th><th>Echo</th></tr></thead><tbody id="extreme"></tbody></table>
<p id="unit"></p>
<div class="rule" id="steps"><h2>V3 sabitken yeni adımlar</h2><p>Bir kodu aşan geçişler. RGB ve renk sayıları kesişebilir.</p>
<table><thead><tr><th>Kapsam</th><th>RGB</th><th>Renk</th></tr></thead><tbody id="counts"></tbody></table><p id="flags"></p></div>
</section></div>
<section id="still"><h2>Echo için ayrı JPEG kontrolü</h2><p>Tek bir The Witcher 3 sahnesinin üç stilinden dokuz sabit JPEG kullanıldı. Saklama sonrasında NVIDIA N3 paneline göre RMS hata V3’te 4,06554 ve Echo’da 4,03870 oldu. Buna rağmen 288 bölgenin 195’inde Echo daha çok hata verdi. N1 hatası 7,60752’den 7,62522’ye yükseldi.</p><p>Geçmiş geçerli ve görüntü sabitti. Yeni yüzeye katkı aktarımı devreye girmedi. Bu ölçüm diğer adaylara veya hareketli oyuna genellenemez.</p></section>
<details><summary>Kaynaklar ve çevrimdışı doğrulama</summary>
<p>Ölçümler yazılımsal Vulkan üzerinde alındı. Fiziksel GPU performansı, gecikme ve oyun içi FPS ölçülmedi. Her yöntem ayrı gösterilir. Echo’ya göre yüzde, V3 üzerinden verilen iki hata oranının bölümünden türetilir. Sıfır payda veya eksik ölçüm çizgiyle gösterilir.</p>
<p>Arşivi açtıktan sonra Python 3.10 veya daha yeni sürümle çalıştırın. İlk komut testleri, ikinci komut açılmış raporu ve CSV’yi doğrular. Son ikisi paketi yeniden üretir ve denetler.</p>
<pre>python3 -B -m unittest test_overview26
python3 -B overview26.py --check-files .
python3 -B overview26.py --write .
python3 -B overview26.py --check .</pre><div id="pins"></div></details>
</main><script type="application/json" id="dataset">__DATA__</script>
<script>
const data=JSON.parse(document.getElementById('dataset').textContent), all=data.methods, $=x=>document.getElementById(x);
const tr=x=>x==='V3'?x:x[0].toUpperCase()+x.slice(1), num=(x,n=0)=>x==null?'—':x.toLocaleString('tr-TR',{minimumFractionDigits:n,maximumFractionDigits:n});
const words={flat:'Düz',dark:'Koyu',walk30:'30 Hz',walk60:'60 Hz',rise:'Işık',counter:'Zıt hareket',brake:'Fren',step:'Basamak',strand:'Tel',inlay:'Çapraz',warm_near:'Sıcak ön plan',cool_near:'Soğuk ön plan',clear:'Doğru hareket',offset:'Öteleme',jitter:'Bozuk vektör',jitter_offset:'Bozuk + öteleme'};
function label(tag){let [n,x,y]=tag.split('/');return (n==='base'?'A':'B')+' · '+(words[x]||x)+' · '+(words[y]||y)}
function relative(a,b){return a==null||b==null||b===-100?null:(a-b)*100/(100+b)}
function pc(x){let a=x==null?'—':x===0?'0,00':(x<0?'−':'+')+(Math.abs(x)<.005?'&lt;0,01':num(Math.abs(x),2));return '<td class="num '+(x<0?'y':x>0?'r':'')+'">'+a+'</td>'}
let group='fringe';
for (let m of Object.keys(all))$('method').add(new Option(tr(m),m));
$('method').value=all.filament?'filament':'echo';
function draw(){
 const m=$('method').value,b=$('base').value,g=all[m][group],ref=all[b][group],n=Object.keys(g.cases).length;
 document.querySelectorAll('#groups button').forEach(o=>o.setAttribute('aria-pressed',String(o.dataset.key===group)));
 let table=Object.entries(g.cases).map(([k,v])=>[k,v.map((x,i)=>relative(x,ref.cases[k][i]))]);
 $('description').textContent=tr(m)+' / '+tr(b)+' · Değişim (%)';
 $('rows').innerHTML=table.map(([k,v])=>'<tr><td title="'+k+'">'+label(k)+'</td>'+v.map(pc).join('')+'</tr>').join('');
 $('summary').innerHTML='<div class="cards">'+['İz','Dalgalanma','Renk'].map((title,i)=>{
 let a=table.map(row=>row[1][i]),low=a.filter(x=>x<0).length,high=a.filter(x=>x>0).length,equal=a.filter(x=>x===0).length;
 return '<div class="card"><div class="row"><b>'+title+'</b><strong class="'+(high?"r":"") +'">'+high+' / '+n+' artış</strong></div><div class="bar"><i style="width:'+low*100/n+'%"></i><b style="width:'+high*100/n+'%"></b></div><div class="muted">'+low+' azaldı · '+equal+' eşit · '+high+' arttı'+(low+equal+high<n?' · eksik veri':'')+'</div></div>'}).join('')+'</div>';
 $('same').textContent=tr(m)+' ve Echo, '+n+' koşulun '+g.same+' tanesinde aynı ham RGB8 kaydını verdi.';
 let i=Number($('metric').value),p=g.peaks[i];
 $('extreme').innerHTML=['pixel','patch','frame'].map((z,j)=>{let h=p[z],d=h.count||1;
 let cell=k=>num(h.scores[k]==null?null:h.scores[k]/d,j===2?2:0);
 return '<tr><td><b>'+['Piksel','5×5 yama','Kare ortalaması'][j]+'</b><small>'+label(h.tag)+'<br>Kare '+h.frame+' · '+(j===2?num(h.count)+' merkez':'('+h.x+', '+h.y+') · Yaş '+h.age)+'</small></td><td><b>'+cell(m)+'</b></td><td>'+cell('V3')+'</td><td>'+cell('echo')+'</td></tr>'}).join('');
 $('unit').textContent='Her satırda '+tr(m)+' için tepe değeri ve aynı konumdaki kontroller var. Birim '+(i===0?'kod':'kod²')+'. Yama toplam, kare merkez başına ortalama. Çizgi, özetin o konumda kontrol vermediğini gösterir.';
 let u=g.new, total=k=>Object.values(all[m]).reduce((a,x)=>a+x.new['scene_'+k],0);
 $('counts').innerHTML=[['Seçili küme · Olay',u.scene_step,u.scene_colour],['Temiz eş',u.control_step,u.control_colour],['Olay − eş',u.paired_step,u.paired_colour],['36 koşul · Olay',total('step'),total('colour')]].map(([s,a,c])=>'<tr><td>'+s+'</td><td>'+num(a)+'</td><td>'+num(c)+'</td></tr>').join('');
 $('flags').textContent='Seçili kümede '+num(u.edges)+' yeni kenar, '+num(u.halo)+' parlaklık taşması göstergesi ve iki kodu aşan '+num(u.area)+' yeni hata örneği.';
}
$('pins').innerHTML=Object.entries(data.sources).map(([k,v])=>'<p>'+k+'<br><code>'+v+'</code></p>').join('')+'<p>Echo JPEG özeti · echostill26.json<br><code>__STILL__</code></p>';
document.querySelectorAll('#groups button').forEach(el=>el.onclick=()=>{group=el.dataset.key;draw()});
for(let k of ['method','base','metric'])$(k).onchange=draw;
draw();
</script></body></html>
'''


def payload(files):
    checked_still()
    data = collect(files)
    raw = json.dumps(data,allow_nan=False,separators=(",",":")).replace("<","\\u003c")
    note="Son 16 koşul Echo için bağımsız sınavdı. Bu 36 koşul artık geliştirme verisi. Yeni sürüm yayımlanmadı."
    if "filament" in data["methods"]:
        g=data["methods"]["filament"]
        require(all(max(v)<0 for group in g.values() for v in group["cases"].values()),"Filament ortalamaları")
        require(sum(group["new"]["scene_colour"]for group in g.values())==10500,"Renk adımı")
        note="Filament her koşulda üç ortalama hatayı da düşürdü. V3’te renk sabitken 10.500 yeni renk adımı görüldü. "+note
    if "tenon" in data["methods"]:
        u=data["methods"]["tenon"]
        require(sum(group["new"]["scene_colour"]for group in u.values())==9494,"Tenon sayımı")
        note="Filament ve Tenon 36 koşulun her birinde üç ortalama hatayı da düşürdü. V3’te renk sabitken Filament 10.500, Tenon 9.494 yeni renk adımı üretti. Son 16 koşul Echo için bağımsızdı. Bu 36 koşul artık geliştirme verisi."
    page = PAGE.replace("__SUMMARY__",note).replace("__DATA__",raw).replace("__STILL__",STILL_SHA)
    return {TITLE+".html":page.encode(), TITLE+".csv":spreadsheet(data), **files,
            **{k:(D/k).read_bytes() for k in ("overview26.py","test_overview26.py")}}


def package(bundle):
    data = io.BytesIO()
    with zipfile.ZipFile(data,"w") as archive:
        for name, content in bundle.items():
            archive.writestr(zipfile.ZipInfo(name),content,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    return data.getvalue()


def audit(blob, expected):
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        require(archive.namelist()==list(expected) and not archive.testzip(), "Arşiv düzeni")
        for k,v in expected.items():
            require(archive.read(k)==v,"İçerik farklı "+k)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    a = p.add_mutually_exclusive_group(required=True)
    a.add_argument("--write",type=Path)
    a.add_argument("--check",type=Path)
    a.add_argument("--check-files",type=Path)
    args = p.parse_args()
    root = args.write or args.check or args.check_files
    bundle = payload(discover(D))
    target = root/(TITLE+".zip")
    if args.write:
        root.mkdir(parents=True,exist_ok=True)
        data = package(bundle)
        audit(data,bundle)
        for ext in (".html",".csv"):
            (root/(TITLE+ext)).write_bytes(bundle[TITLE+ext])
        target.write_bytes(data)
    for ext in (".html",".csv"):
        require((root/(TITLE+ext)).read_bytes()==bundle[TITLE+ext], "Rapor değişti")
    if not args.check_files:
        audit(target.read_bytes(),bundle)
        print(target,sha(target.read_bytes()))
    print(len(collect(discover(D))["methods"]),"yöntem, 36 koşul")


if __name__=="__main__":
    main()
