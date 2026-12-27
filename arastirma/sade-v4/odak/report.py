"""Ölçüm özetinden çevrimdışı Türkçe Odak raporunu üretir."""
import argparse
import json
import math
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / "evidence/all.json"
FIELDS = """n3 n1 darkColor horizontal darkChroma tilesWorse hueNew emptyNew hueWorse
surfaceNew transferHue transferEmpty transferWorse flatTrail flatFluct flatWorse textureTrail textureFluct wallTrail wallFluct
light blindTrail blindFluct blindWorse blindSteps math reads writes barriers rawMax roundedDiff""".split()


def render(data,extra=None):
    names = {row["name"].lower() for row in data}
    expected=("V3 shield solo union secant plain level ratio localfit grad track tangent firm arc bow span impulse "
              "bridge chord slew lead flux orient split equal reclaim settle hinge balance joint radial collar rebuild netgain potential bend combined plane facet rivet relief timbre ochre vellum agate drift traverse axial margin sector canal ellipse quartz basalt lumen helium horizon zircon opal galena umber prizm amber iris topaz cairn talus mica shale flint slate jasper chert reed willow larch alder elm cedar pine spruce ash birch beech maple hazel holly aspen rowan olive cherry plum quince").split()
    if len(data) not in (17,25,29,33,37,41,45,49,53,57,61,65,69,73,77,81,85,89,93) or [r["name"] for r in data]!=expected[:len(data)]:
        raise ValueError("V3, Shield ve eksiksiz aday grupları gerekli")
    for row in data:
        for field,cap in dict(tilesWorse=288,hueWorse=192,transferWorse=2304,flatWorse=8,blindWorse=48).items():
            if type(row[field]) is not int or not 0<=row[field]<=cap:raise ValueError(field)
        if not row["series"]:
            raise ValueError(row["name"])
        for key in FIELDS:
            x = row[key]
            if key in ("rawMax", "roundedDiff") and row["name"].lower() in ("v3", "shield"):
                if x is not None:
                    raise ValueError(key)
            elif type(x) not in (int, float) or not math.isfinite(x) or x < 0:
                raise ValueError((row["name"], key, x))
    blob = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    n=len(names)-2
    count=(n+1)//4
    html=HTML.replace("__SUMMARY__",blob)
    if extra is not None:
        import extended_report
        html=html.replace('<section id="yontem">',extended_report.returning_section(extra)+extended_report.render(extra)+'<section id="yontem">')
    if n>=31:
        if extra is None:raise ValueError('Eksik açılma denetimi')
        block=extended_report.opening_section(extra)
        html=html.replace('<section id="donus"',block+'<section id="donus"')
    if n>=35:
        html=html.replace('Settle, işlemcide iki nesneyle sınanan 192 açılmada ortalama iz hatasını %69 azalttı. Yazılımsal Vulkan’da ise düz koyu duvar sekiz koşulun tamamında daha fazla dalgalandı.',
                          'Son seride Combined, yazılımsal Vulkan’da düz koyu duvardaki ortalama izi %3,87 azalttı. Aynı yüzeyde dalgalanma %3,07 arttı. Sekiz koşulun dördünde iz daha belirgindi.')
        html=html.replace('<section id="egik"',extended_report.total_section(extra)+'<section id="egik"')
    return (html.replace('4 seri · 15 aday',f'{count} seri · {n} aday')
            .replace('66.048',format(count*16512,',').replace(',','.'))
            .replace('Dört seri iki vekil modelle sekiz CI işinde',f'{count} seri iki vekil modelle {2*count} GitHub Actions işinde'))


HTML = r'''<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>Sade V4 · Odak araştırması</title>
<style>
:root{--ink:#142f34;--muted:#506769;--sea:#00695e;--cool:#d9efea;--rust:#a9381c;--warm:#fbe7de;--line:#d5ded9;--paper:#f5f6f0;--white:#fff;--mono:ui-monospace,"SFMono-Regular",Consolas,"Liberation Mono",monospace}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;font-variant-numeric:tabular-nums}
main,header,footer{width:min(1160px,92%);margin:auto}
header,footer,.flex,.tools,.tabs,.choice,nav{display:flex;gap:18px;align-items:center;flex-wrap:wrap}
header,footer,.flex,.tools{justify-content:space-between}
header{padding:22px 0;border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:10px;font-size:18px;font-weight:780;letter-spacing:-.03em}
.brand small{border-left:1px solid #afbfba;padding-left:12px;color:var(--muted);font-weight:500;letter-spacing:0}
nav,a{font-size:14px;font-weight:600;color:var(--ink);text-underline-offset:4px}
a:hover{color:var(--sea)}
nav a{text-decoration:none}
.hero{display:grid;grid-template-columns:1.35fr 1fr;gap:7%;align-items:center;padding:48px 0}
h1,h2,h3,p{margin:0}
h1,h2,h3{line-height:1.12;letter-spacing:-.04em}
h1{font-size:clamp(38px,5vw,66px);margin:12px 0 16px}
h2{font-size:clamp(24px,3vw,32px)}
h3{font-size:20px}
p{color:var(--muted)}
.hero p{max-width:630px;font-size:17px}
.eyebrow{font-size:12px;font-weight:750;color:var(--sea);letter-spacing:.12em;text-transform:uppercase}
.scope{display:grid;grid-template-columns:repeat(2,1fr);gap:16px 20px}
.scope div{border-top:2px solid var(--ink);padding-top:8px}
.scope strong{font-size:29px;line-height:1.1;letter-spacing:-.04em;display:block}
.scope span,.small,footer{font-size:14px;color:var(--muted)}
.panel{border:1px solid var(--line);background:white;border-radius:16px;overflow:hidden}
.tools{padding:23px 26px;background:var(--ink);color:white}
.tools p{font-size:14px;color:#ccdfdc;margin-top:6px}
.tools label,.label{display:block;font-size:12px;font-weight:600;margin-bottom:5px}
.choice{gap:14px}
button,select{font:inherit;color:inherit;cursor:pointer}
button:focus-visible,select:focus-visible,a:focus-visible{outline:3px solid #f3a63b;outline-offset:3px}
select,.switch{height:42px;border:1px solid #597478;border-radius:8px}
select{background:white;color:var(--ink);min-width:190px;padding:0 14px;font-weight:650}
.switch{display:flex;align-items:stretch;padding:3px}
.switch button{border:0;border-radius:5px;background:transparent;padding:0 14px;font-size:15px;font-weight:600}
.switch [aria-pressed=true]{background:#a8ead7;color:var(--ink)}
.tabs{gap:5px;padding:14px 22px;border-bottom:1px solid var(--line)}
.tabs button{border:0;border-radius:7px;padding:8px 13px;font-size:14px;font-weight:650;background:transparent}
.tabs button:hover{background:var(--paper)}
.tabs [aria-pressed=true]{color:var(--sea);background:var(--cool)}
.compare{display:grid;grid-template-columns:minmax(0,1fr) 285px;gap:30px;padding:26px}
.chart{display:grid;grid-template-columns:1.5fr 1fr 1fr 1fr;column-gap:10px;align-items:center}
.chart>*{padding:10px 0}
.chart .right{text-align:right;font-family:var(--mono);font-size:14px}
.chart .head{font:600 13px system-ui;color:var(--muted);border-bottom:1px solid var(--line)}
.caption{font-weight:600;font-size:14px}
.bars{grid-column:1/-1;display:grid;gap:3px;padding:0 0 10px}
.bars i{height:5px;display:block;background:#adbebd;border-radius:4px}
.bars i:first-child{background:var(--sea)}
.legend{display:inline-block;width:9px;height:9px;border-radius:3px;background:var(--sea);margin-right:5px}
.legend.grey{background:#adbebd}
.up{color:var(--rust);font-weight:700}
.down{color:var(--sea);font-weight:700}
#explain{padding:12px 0 0;border-top:1px solid var(--line)}
aside{background:#f4f6f3;border-radius:10px;padding:22px}
aside p{font-size:13px;margin-top:8px}
.issue{display:grid;grid-template-columns:1fr auto;gap:7px;font-size:14px;margin:19px 0}
.issue strong{font:600 14px var(--mono)}
.rail{grid-column:1/-1;height:6px;background:#dfe6e1;border-radius:10px}
.rail span{display:block;height:100%;background:#ce6546;border-radius:10px}
.warning{background:var(--warm);color:#813820;padding:10px;border-radius:8px}
#liste,#yontem{margin-top:42px}
.flex p{margin-top:8px}
.scroll{margin-top:17px;overflow-x:auto;border:1px solid var(--line);border-radius:12px}
table{width:100%;border-collapse:separate;border-spacing:0;text-align:right;background:white;font-size:14px}
td,th{padding:11px 15px;border-bottom:1px solid #e5eae7;white-space:nowrap}
th{font-weight:650}
th:first-child,td:nth-child(2),th:nth-child(2){text-align:left}
thead th{background:#e5ede9;color:var(--ink);vertical-align:bottom}
th:first-child{position:sticky;left:0;background:inherit;z-index:1;border-right:1px solid var(--line)}
thead tr{background:#e5ede9}
tbody tr{background:white}
tbody tr.control{background:#f0f4f2}
tbody tr:hover{background:#edf6f2}
tbody tr.chosen{background:#d8efe8}
tbody tr.chosen th:first-child{box-shadow:inset 4px 0 var(--sea)}
tbody tr:last-child>*{border-bottom:0}
table button{border:0;background:none;padding:2px 0;font-weight:650}
tbody button{color:var(--sea);text-decoration:underline;text-underline-offset:4px}
thead button{font-size:13px;text-align:inherit}
thead button span{color:#56706d}
td{font-family:var(--mono)}
td:nth-child(2){font:13px system-ui;color:var(--muted)}
.hint{display:block;margin-top:9px}
details{border-top:1px solid #bbc9c4;padding:15px 0}
details:first-of-type{margin-top:20px}
summary{font-weight:650;cursor:pointer}
details p{max-width:930px;margin-top:10px}
footer{border-top:1px solid var(--line);margin:25px auto 0;padding:24px 0 38px}
@media(max-width:880px){.hero{gap:4%;grid-template-columns:1.2fr 1fr}.compare{grid-template-columns:1fr}.issues{display:grid;grid-template-columns:1fr 1fr;column-gap:26px}.issue{margin:12px 0}.tools,.compare{padding:20px}.tabs{padding:10px 14px}}
@media(max-width:680px){header{padding:14px 0}nav{display:none}.hero{display:block;padding:28px 0}.hero p{font-size:15px}.scope{margin-top:22px}.scope strong{font-size:24px}.scope span{font-size:13px}.tools,.compare,aside{padding:15px}.tools h2{font-size:22px}.choice{gap:7px;width:100%;justify-content:space-between}.switch button{padding:0 10px}select{padding:0 6px;min-width:0;width:100%}.choice>div:first-child{flex:1;min-width:125px}.tabs{gap:2px;padding:8px}.tabs button{font-size:13px;padding:7px}.chart{grid-template-columns:repeat(3,minmax(0,1fr));gap:3px 4px}.chart .caption{grid-column:1/-1;padding-bottom:0}.chart .head:first-child{display:none}.chart .right{font-size:13px;padding:5px 0}.chart .head.right{font-size:12px}.issues{display:block}.small{font-size:13px}.compare{gap:18px}td,th{padding:10px}#liste,#yontem{margin-top:30px}}
@media print{header nav,button,select,.switch{display:none}.compare{grid-template-columns:1fr 230px}.scroll{overflow:visible}table{font-size:10px}table button{display:inline;font-size:10px}td,th{padding:4px}.tools{color:var(--ink);background:white}.tools p{color:var(--muted)}.choice{display:none}.panel,tr,details{break-inside:avoid}}
</style>
</head>
<body>
<header><div class="brand">
<svg aria-hidden="true" width="33" height="28" viewBox="0 0 33 28"><path fill="#00695e" d="M0 26 9 2h6L6 26zM10 26 19 2h6l-9 24z"/><path fill="#cf613b" d="M20 26 27 8h6l-7 18z"/></svg>
Sade V4 <small>Odak araştırması</small></div>
<nav><a href="#karsilastir">Karşılaştır</a><a href="#liste">Tüm adaylar</a><a href="#yontem">Yöntem</a></nav></header>
<main>
<section class="hero">
<div><div class="eyebrow">3,00 güç ayarı · 4 seri · 15 aday</div>
<h1>V3 korunuyor.</h1>
<p>Hiçbir aday bütün kabul koşullarını karşılamadı. Settle, işlemcide iki nesneyle sınanan 192 açılmada ortalama iz hatasını %69 azalttı. Yazılımsal Vulkan’da ise düz koyu duvar sekiz koşulun tamamında daha fazla dalgalandı. Fiziksel ekran kartlarında oyun, kare süresi ve gecikme ölçümleri eksik.</p></div>
<div class="scope" aria-label="Deney kapsamı">
<div><strong>288</strong><span>görüntü bölgesi</span></div>
<div><strong>192 + 2.304</strong><span>çizgi koşulu</span></div>
<div><strong>66.048</strong><span>yazılımsal Vulkan karesi</span></div>
<div><strong>48</strong><span>çapraz açılma koşulu</span></div>
</div>
</section>
<noscript>Karşılaştırma için tarayıcınızda JavaScript’i etkinleştirin. Hesaplar bu dosyada yerel olarak çalışır.</noscript>
<section class="panel" id="karsilastir" aria-label="Aday karşılaştırması">
<div class="tools">
<div><h2 id="title">Aday karşılaştırması</h2><p id="intro"></p></div>
<div class="choice">
<div><label for="pick">Aday</label><select id="pick"></select></div>
<div><span class="label" id="refname">Karşılaştırma</span><div class="switch" id="switch" role="group" aria-labelledby="refname"></div></div>
</div></div>
<div id="tabs" class="tabs" role="group" aria-label="Ölçü grubu"></div>
<div class="compare">
<div><div id="chart" class="chart" aria-live="polite"></div><p id="explain" class="small"></p></div>
<aside><h3>V3’e göre kayıplar</h3><p>Adayın V3’ten daha yüksek hata veya değişim ürettiği koşullar.</p>
<div id="issues" class="issues"></div><p id="caution"></p></aside>
</div></section>
<section id="liste">
<article style="padding:0 20px;border-left:4px solid #ce6546;margin-bottom:36px">
<h3>192 koşuldaki sonuç daha geniş sınamada tekrarlanmadı.</h3>
<p style="margin-top:9px;max-width:1000px">Arc, Bow ve Span geliştirmede kullanılan 192 koşulda yeni renk adımı üretmedi. İzlek’in 2.304 koşulunda üçü de sınırı aştı. Arc iki çizgi rengini karşılaştırırken 72, boş yüzeyle karşılaştırırken 126 yeni adım üretti. Shield için bu sayılar 2.862 ve 4.644 oldu. Ayrıntılar için “Geniş çizgi testi”ni seçin.</p>
</article>
<div class="flex"><div><h2 id="tableTitle">Tüm adaylar</h2><p class="small">Sütun başlığıyla sıralayın. Aday adına dokunarak ayrıntıları açın.</p></div>
<label class="small">Ölçüler <select id="group"></select></label></div>
<div class="scroll" tabindex="0" role="region" aria-labelledby="tableTitle">
<table><thead id="thead"></thead><tbody id="tbody"></tbody></table></div>
<span class="small hint">İlk iki satır sabit kontroldür. Seçili kontrole göre artışlar turuncu, azalışlar yeşildir. Koyu renk genliği ve komut sayıları renklendirilmez. “—” ölçüm yapılmadığını belirtir.</span>
</section>
<section id="yontem">
<h2>Ölçümlerin kapsamı</h2>
<details open><summary>Hangi koşulda V3’ün yerine geçilebilir?</summary>
<p>Aynı koşulda iz azalırken kontrol hatası, renk sapması, zamansal değişim ve en kötü sahne gerilememeli. Sabit görüntüde ayrıntı korunmalı. Bu tablolar ayrı ölçüleri gösterir. Birindeki üstünlük diğer kayıpları telafi etmez. Shield, önceki çalışmadan alınan ikinci kontroldür.</p>
<p>Fiziksel RX 9070 XT üzerinde V3/V4/V3 karşılaştırması, gerçek NVIDIA kayıtları, FPS, en düşük %1 FPS, p95 ve p99 kare süreleri ile girişten görüntüye gecikme doğrulanmadan kabul verilemez.</p></details>
<details><summary>Sabit görüntü ve ince çizgiler</summary>
<p>Tek bir The Witcher 3 sahnesinin dokuz JPEG dosyası üç görsel stili kapsar. Her stilde 32 bölge katsayılar için ayrıldı, kalan 96 bölge ölçüldü. Toplam 288 bölge aynı sahneye aittir. N1 ve N3, NVIDIA tarafında birinci ve üçüncü değerlendirme çıktısına göre hatanın kareli ortalamasının kareköküdür.</p>
<p>192 çizgi koşulunda iki farklı rengin eş parlaklıktaki etkileri ve boş yüzeyle farkları izlendi. Renk, R−G ve B−G bileşenleriyle ölçüldü. Çizgi ve eski görüntü örnekleri geliştirme sırasında kullanıldı. Çapraz açılma sınaması ilk 15 aday için yeniydi. Sonraki serilerde bilinen bir gerileme testi olarak kullanıldı.</p></details>
<details><summary>Vulkan tekrarları ve yeni duvar deneyi</summary>
<p>Dört seri iki vekil modelle sekiz CI işinde çalıştırıldı. Her işte kontrollerle birlikte 8.256 kare sayıldı. Toplam 66.048 kare tekrarlanan kontrolleri de içerir. Hızlar 30, 45, 60 ve 90 Hz’dir. Bu değerler deneyin giriş hızlarıdır. Oyunda elde edilen FPS’yi göstermez.</p>
<p>Çapraz açılma deneyi üç zemin, iki vekil model, iki başlangıç fazı ve dört hızın 48 birleşimini kapsar. Nesneli ve boş akışlar karşılaştırıldı. İz, yüzey açıldıktan sonraki ilk üç karede mutlak RGB hatasının ortalamasıdır. Değişim, ardışık karelerde bu hatanın farkının mutlak ortalamasıdır. Hızlı sönme de değişimi yükseltebilir.</p></details>
<details><summary>Gölgelendirici ve sayısal doğrulama</summary>
<p>SPIR-V sayımları derleyicinin eniyilediği kodu tanımlar. İlk seride görüntü okuması 674 yerine 666 olduğundan mevcut denetim başarısız oldu. İşlem sayısından çalışma süresi veya donanım maliyeti çıkarılamaz.</p>
<p>Merkez hesabı ayrıca yazılımsal Vulkan’da NumPy ile karşılaştırıldı. Her adayda iki faz ve altı güven grubu için 1.337.976 kanal sınandı. Eşik, yuvarlama öncesi en büyük mutlak fark için 0,0001 RGB8 kodudur. FP16 ve ardından RGB8 yuvarlaması tek kodluk fark oluşturabilir. Bu sınama grup dışı korumayı veya tam kare işleyişini kapsamaz.</p></details>
</section>
</main>
<footer><span>Sade V4 · Odak · Çevrimdışı ölçüm raporu</span>
<a href="https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.1.19-sade-v4/arastirma/sade-v4/odak" target="_blank" rel="noopener noreferrer">Kaynak kodu ve ölçüm kayıtları ↗</a></footer>
<script id="data" type="application/json">__SUMMARY__</script>
<script>
'use strict';
const rows=JSON.parse(document.getElementById('data').textContent);
const el=id=>document.getElementById(id);
const esc=v=>String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const controls=rows.filter(r=>['v3','shield'].includes(r.name.toLowerCase()));
const candidates=rows.filter(r=>!controls.includes(r));
const name=r=>r.name.charAt(0).toUpperCase()+r.name.slice(1);
const labels={
 n3:'N3 hatası',n1:'N1 hatası',darkColor:'Koyu renk hatası',horizontal:'Yatay fark hatası',
 darkChroma:'Koyu renk genliği',tilesWorse:'Bölge kaybı / 288',
 hueNew:'Yeni renk adımı',emptyNew:'Yeni boş adımı',hueWorse:'Renk kaybı / 192',surfaceNew:'Yeni yüzey farkı',
 transferHue:'Yeni renk adımı',transferEmpty:'Boş yüzeye göre adım',transferWorse:'Renk kaybı / 2.304',
 flatTrail:'Koyu düz iz',flatFluct:'Koyu düz değişim',flatWorse:'Düz kayıp / 8',
 textureTrail:'Koyu dokuda iz',textureFluct:'Dokuda değişim',wallTrail:'Renkli duvar izi',
 wallFluct:'Renkli değişim',light:'Işık sonrası iz',
 blindTrail:'Açılma izi',blindFluct:'Açılma değişimi',blindWorse:'Kayıp / 48',blindSteps:'Yeni RGB adımı',
 math:'Aritmetik',reads:'Okuma',writes:'Yazma',barriers:'Bariyer',rawMax:'En büyük fark',roundedDiff:'Farklı RGB8'
};
const groups=[
 ['Özet','n3 darkColor hueNew flatFluct blindFluct',
  'N3 ve koyu renk hatası sabit görüntüden, yeni renk adımları ince çizgi deneyinden gelir. Son iki ölçü koyu düz duvarı ve yeni açılan yüzeyleri izler.'],
 ['Sabit görüntü','n3 n1 darkColor horizontal darkChroma tilesWorse',
  'Birim 8 bit RGB kodudur. Koyu renk genliğinde NVIDIA N3 değeri 8,5353’tür. Genliğin azalması tek başına iyileşme göstermez. Bölge kaybı, N3 hatası V3’ü aşan bölge sayısıdır.'],
 ['İnce çizgi','hueNew emptyNew hueWorse surfaceNew',
  'Yeni adım, V3 sabitken bir kodu aşan renk farkıdır. İki çizgi rengi arasında 18.432, çizgi ile boş yüzey arasında 36.864 geçiş vardır. Son sütun 32 kodluk dokuda iki komşu değiştiğinde V3’ün sabit kaldığı 5.750 örneği kapsar.'],
 ['Geniş çizgi testi','transferHue transferEmpty transferWorse',
  'İzlek’in 2.304 koşulunda FP16 ve ardından RGB8 ölçümü. V3 sabitken bir kodu aşan yeni adımlar, iki çizgi rengi arasında 221.184 ve çizgi ile boş yüzey arasında 442.368 geçişte sayıldı. Kayıp sayısı, renk adımlarının RMS değeri V3’ü aşan koşulları gösterir.'],
 ['Vulkan','flatTrail flatFluct flatWorse textureTrail textureFluct wallTrail wallFluct light',
  'Düz yüzeyler iki vekil ve dört hızda ölçüldü. Koyu dokuda ve 18 ışık koşulunda ilk altı karenin izi gösterilir. Kayıp sayısı koyu düz yüzeyin değişiminde V3’ü aşan koşulları verir.'],
 ['Çapraz açılma','blindTrail blindFluct blindWorse blindSteps',
  'FP16 ve ardından RGB8’e yuvarlanan 48 çapraz açılma koşulu. Yeni adım, V3’ün RGB hatası sabitken en az bir kanalda bir kodu aşan değişimdir. Kayıp sayısı ortalama değişimi V3’ü aşan koşulları verir.'],
 ['SPIR-V','math reads writes barriers rawMax roundedDiff',
  'İlk dört sütun statik komut sayılarıdır. Son ikisi NumPy ile Vulkan arasındaki en büyük ham farkı ve FP16 sonrasında RGB8 değeri farklı olan kanal sayısını gösterir. Kontroller için bu iki ölçüm yoktur.']
];
const digits={n3:4,n1:4,darkColor:4,horizontal:4,darkChroma:4,rawMax:9,
 flatTrail:5,flatFluct:5,textureTrail:5,textureFluct:5,wallTrail:5,wallFluct:5,light:5,blindTrail:5,blindFluct:5};
const neutral=['darkChroma','math','reads','writes','barriers'];
const fmt=(x,k)=>x==null?'—':x.toLocaleString('tr-TR',{minimumFractionDigits:digits[k]||0,maximumFractionDigits:digits[k]||0});
function delta(v,r,k){
 if(v[k]==null||r[k]==null)return ['—',''];
 const d=v[k]-r[k], rounded=Number(d.toFixed(digits[k]||0));
 return [(rounded>0?'+':'')+fmt(rounded,k),neutral.includes(k)||!rounded?'':(rounded>0?'up':'down')];
}
let active=candidates.find(r=>r.name==='relief')||candidates.find(r=>r.name==='combined')||candidates.find(r=>r.name==='settle')||candidates.find(r=>r.name==='arc'), base=controls[0], group=0, order='', direction=1;
const option=(label,index)=>'<option value="'+index+'">'+esc(label)+'</option>';
el('pick').innerHTML=candidates.map((r,i)=>option(name(r),i)).join('');
el('group').innerHTML=groups.map((g,i)=>option(g[0],i)).join('');
el('pick').onchange=e=>{active=candidates[+e.target.value];render()};
el('group').onchange=e=>chooseGroup(+e.target.value);
function chooseGroup(i){group=i;order='';direction=1;render()}
function buttons(id,items,selected,choose){
 const node=el(id);
 node.innerHTML=items.map((s,i)=>'<button aria-pressed="'+(i===selected)+'">'+esc(s)+'</button>').join('');
 Array.from(node.children).forEach((b,i)=>b.onclick=()=>{choose(i);el(id).children[i].focus({preventScroll:true})});
}
function chart(keys){
 el('title').textContent=name(active)+' ve '+name(base);
 el('intro').textContent=active.series+' serisi · 3,00 güç ayarı';
 let html='<div class="head">Ölçü</div><div class="head right"><i class="legend"></i>'+esc(name(active))+
 '</div><div class="head right"><i class="legend grey"></i>'+esc(name(base))+'</div><div class="head right">Fark</div>';
 for(const k of keys){
  const [value,cl]=delta(active,base,k);
  const top=Math.max(active[k],base[k])||1;
  const bar=r=>'<i style="width:'+(100*(r[k]||0)/top)+'%"></i>';
  html+='<div class="caption">'+labels[k]+'</div><div class="right">'+fmt(active[k],k)+'</div>'+
  '<div class="right">'+fmt(base[k],k)+'</div><div class="right '+cl+'">'+value+'</div>'+
  '<div class="bars" aria-hidden="true">'+bar(active)+bar(base)+'</div>';
 }
 el('chart').innerHTML=html;
 el('explain').textContent=groups[group][2]+' Her satırın ölçeği ayrıdır. Fark, aday eksi '+name(base)+' değeridir.';
 if(active.series==='Açılma')el('explain').textContent+=' Bu seride CPU çizgi ve 48 açılma testlerinde yeni yüzey işareti sıfır. Dört yöntem bu koşullarda Settle ile aynı sonucu veriyor.';
 const issues=[['tilesWorse',288,'Bölge · N3 hatası'],['hueWorse',192,'Çizgi · renk adımı'],
 ['transferWorse',2304,'Geniş çizgi testi'],['flatWorse',8,'Düz duvar · değişim'],['blindWorse',48,'Yeni duvar · değişim']];
 el('issues').innerHTML=issues.map(([key,count,label])=>'<div class="issue"><span>'+label+
 '</span><strong>'+active[key]+' / '+count+'</strong><div class="rail"><span style="width:'+
 (100*active[key]/count)+'%"></span></div></div>').join('');
 const changed=active.reads!==controls[0].reads;
 el('caution').className=changed?'warning':'';
 el('caution').textContent=changed?'Okuma sayısı V3’ten farklı ('+active.reads+' / '+controls[0].reads+'). İlk seri bu denetimi geçemedi.':
 'Bu beş sayaç her zaman V3’e göredir. Diğer kabul koşulları da geçerlidir.';
 if(active.rawMax>.0001){
  el('caution').className='warning';
  el('caution').textContent='CPU ile Vulkan arasındaki fark 0,0001 sınırını aştı. Aday elendi.';
 }
}
function table(keys){
 const cols=['name','series',...keys];
 el('tableTitle').textContent='Tüm adaylar · '+groups[group][0];
 el('thead').innerHTML='<tr>'+cols.map(k=>'<th scope="col" aria-sort="'+(k===order?(direction>0?'ascending':'descending'):'none')+
 '"><button data-key="'+k+'">'+(labels[k]||(k==='name'?'Yöntem':'Seri'))+
 ' <span aria-hidden="true">'+(k===order?(direction>0?'↑':'↓'):'↕')+'</span></button></th>').join('')+'</tr>';
 const sorted=candidates.slice();
 if(order)sorted.sort((a,b)=>direction*(typeof a[order]==='string'?a[order].localeCompare(b[order],'tr'):a[order]-b[order]));
 el('tbody').innerHTML=[...controls,...sorted].map(r=>{
  const i=candidates.indexOf(r),display=esc(name(r));
  return '<tr class="'+(r===active?'chosen':i<0?'control':'')+'"><th scope="row">'+
   (i<0?display:'<button data-row="'+i+'">'+display+'</button>')+'</th><td>'+esc(r.series)+'</td>'+
   keys.map(k=>'<td class="'+(i<0?'':delta(r,base,k)[1])+'">'+fmt(r[k],k)+'</td>').join('')+'</tr>';
 }).join('');
}
el('thead').onclick=e=>{
 const b=e.target.closest('button');if(!b)return;
 const k=b.dataset.key;
 direction=order===k?-direction:1;order=k;
 table(groups[group][1].split(' '));
 el('thead').querySelector('[data-key="'+k+'"]').focus({preventScroll:true});
};
el('tbody').onclick=e=>{
 const b=e.target.closest('button');if(!b)return;
 active=candidates[+b.dataset.row];render();
 el('karsilastir').scrollIntoView();el('pick').focus({preventScroll:true});
};
function render(){
 el('pick').value=candidates.indexOf(active);el('group').value=group;
 buttons('tabs',groups.map(g=>g[0]),group,chooseGroup);
 buttons('switch',controls.map(name),controls.indexOf(base),i=>{base=controls[i];render()});
 const keys=groups[group][1].split(' ');
 chart(keys);table(keys);
}
render();
</script>
</body>
</html>
'''


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data=json.loads(SOURCE.read_text())
    if len(data)!=37:raise ValueError("Tüm serileri doğrulamak için önce audit.py çalıştırın")
    extra=json.loads(SOURCE.with_name('extended.json').read_text())
    args.output.write_text(render(data,extra),encoding="utf-8")
