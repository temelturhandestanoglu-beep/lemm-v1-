"""Create the offline reader from captured data. No runtime network dependencies."""
from pathlib import Path
import json,sys,statistics
import read_pan,read_ci
h=Path(__file__).resolve().parent
def load(f):return json.loads((h/f).read_text())
data=load('evidence/summary.json')['follow']
pan=load('evidence/pan.json')
sweep=read_pan.read()
q=load('quiet/longtest.json')
s=load('settled.json')
def fmt(x,d=3):
    if x is None:return '—'
    return f'{x:.{d}f}'.replace('.',',')
def table(head,rows):
    return '<div class="wrap"><table><thead><tr>'+''.join('<th>'+a+'</th>' for a in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+a+'</td>' for a in r)+'</tr>' for r in rows)+'</tbody></table></div>'
def panel(g):
    a=data[g];mm=a['mean'];effects=g=='effects'
    t=table(['Ölçü','V3','Dört komşu','Kademeli'],[[label]+[fmt(mm[m][k]*(100 if k=='area' else 1),4 if g=='intact' else 3) for m in ('V3','raw','blend')] for k,label in
            ([('trail','İlk 6 kare'),('near1','İlk kare'),('near2','İkinci kare'),('area','Alan (%)'),('fluct','Dalgalanma'),('chroma','Renk')] if effects else [('trail','İlk 3 kare'),('area','Alan (%)'),('tail','4–7. kare'),('control','Kontrol'),('fluct','Dalgalanma'),('step','Kenar'),('chroma','Renk')])])
    return t+f"<p>Kademeli yöntemde ortalama fark {a['count']} koşulun {a['above_V3']['blend']['trail']} tanesinde V3’ten büyük.</p>"
def ptable(group):
    p=pan[group]
    return table(['Kamera','V3','Dört komşu','A/B','Sınırlı A/B'],[[k]+[fmt(p[z][m]['mean'],4) for m in ('V3','raw','axis','soft')] for z,k in [('temporal','Zaman'),('stop','Dur-kalk'),('band','Kenar bandı'),('control','Kontrol'),('opened','Açılan yer'),('area','Alan (%)')]])
def vtable(speed):
    mask=[k for k in sweep['V3'] if k[1]==speed]
    def item(z,m):
        a=[sweep[m][k][z] for k in mask if sweep[m][k][z]!=None]
        return fmt(statistics.mean(a),4) if a else '—'
    return table(['Kamera','V3','Dört komşu','A/B','Sınırlı A/B'],[[k]+[item(z,m) for m in ('V3','raw','axis','soft')] for z,k in [('temporal','Zaman'),('stop','Dur-kalk'),('band','Kenar bandı'),('control','Kontrol'),('opened','Açılan yer'),('area','Alan (%)')]])
def interactive(key,items):
    return '<label for="'+key+'">Görünümü seç</label><select id="'+key+'" onchange="pick(this)">'+''.join(f'<option value="{j}">{k}</option>' for j,(k,v) in enumerate(items))+'</select><div class="view">'+''.join('<article'+(' hidden' if j else '')+'>'+v+'</article>' for j,(k,v) in enumerate(items))+'</div>'
views=interactive('duvar',[(name,panel(g)) for name,g in [('Kesintisiz ağ · 30 ve 60','intact'),('Tüm hızlar · ağır koşullar dahil','moving'),('Koyu duvar · dört hız','dark'),('Aynı zeminlerde üç kare kesinti','same_stress'),('Ek hızlar · 45 ve 90','extra_hz'),('Ani ışık sonrası','effects')]])
cams=interactive('kamera',[(name,ptable(g)) for name,g in [('Kesirli hızlar','fractional'),('Tam piksel hızları','integer'),('Tüm hızlar','all')]]+[(fmt(v,3)+' piksel / kare',vtable(v)) for v in read_pan.speeds])
longtable=table(['CPU · RMS','V3','Dört komşu','A/B','Sınırlı A/B'],[[lab]+[fmt(q['mean'][k][i],4) for i in [0,1,3,4]] for k,lab in [('moving','Hareket'),('brake','Fren'),('rest','Diğer sabit'),('flash','Işık'),('stale_B','Eski B')]])
nvidia=table(['Stil','V3 → N3','Komşu → N3','Azalma','Gerileyen'],[[style.capitalize(),fmt(z['V3']['N3']),fmt(z['four']['N3']),'%'+fmt(z['reduction_pct'],2),str(z['four']['worse'])+' / 32'] for style,z in s.items()])
n1=table(['Stil','V3 → N1','Komşu → N1'],[[style.capitalize(),fmt(z['V3']['N1']),fmt(z['four']['N1'])] for style,z in s.items()])
def bars():
    row=''
    val=data['intact']['mean']
    for m,name,c in [('V3','Sade V3','#88bcb4'),('raw','Dört komşu','#ea9f6b'),('blend','Kademeli','#7567b7')]:
        k=val[m]['area']*100
        row+=f'<div class="bar"><span>{name}</span><div><i style="background:{c};width:{k*100/25:.3f}%"></i></div><b>%{fmt(k,2)}</b></div>'
    return row
content="""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sade V4 • Dört komşu</title>
<style>
*{box-sizing:border-box} body{margin:0;background:#f6f5f0;color:#152e32;font:16px/1.55 system-ui,sans-serif}main{max-width:900px;margin:auto;padding:26px 22px 52px}header{background:#123439;color:#f7f7ed;border-radius:20px;padding:clamp(20px,4.8vw,42px)}header p{color:#e0eeea;margin-bottom:0}header strong{color:#f5cba9}h1,h2{letter-spacing:-.035em;line-height:1.14;text-wrap:balance}h1{font-size:clamp(31px,6.5vw,53px);margin:.45em 0}h2{font-size:clamp(23px,4vw,30px);margin:0 0 17px}h3{font-size:17px}small,label,.cap{font-size:13px;letter-spacing:.025em}label,.cap{font-weight:650}.cap{color:#39756c;margin-bottom:.6em}section{padding:26px 3px;border-bottom:1px solid #bccdc7}a{color:#14625c;text-underline-offset:3px}p{margin:.8em 0}select{width:100%;display:block;border:1px solid #87a7a2;background:white;color:#123439;font:inherit;border-radius:9px;padding:10px;margin:6px 0 14px}select:focus-visible,summary:focus-visible{outline:3px solid #9b70dc}.wrap{overflow:auto;border:1px solid #d2dbd6;border-radius:11px;margin:12px 0}table{width:100%;border-collapse:collapse;background:white;font-variant-numeric:tabular-nums;font-size:15px}td,th{padding:10px 9px;text-align:right;line-height:1.3}th{font-size:13px;background:#e1ebe7}td:first-child,th:first-child{text-align:left}td:first-child{font-weight:580}tbody tr+tr{border-top:1px solid #e0e5e1}td:nth-child(2){background:#f0f7f4}.bar{display:grid;grid-template-columns:105px 1fr 66px;align-items:center;gap:7px;font-size:14px;padding:4px 0;font-variant-numeric:tabular-nums}.bar div{height:14px;background:#e1e5df;border-radius:4px}.bar i{display:block;height:100%;border-radius:4px}.bar b{text-align:right}summary{cursor:pointer;font-weight:650;color:#14625c}details{margin:14px 0}.note{font-size:14px;color:#445755}.sub{color:#aad8d1}footer{font-size:14px;padding:20px 0}code{overflow-wrap:anywhere} @media(max-width:550px){main{padding:12px 10px 34px}section{padding:23px 4px}td,th{padding:8px 4px;font-size:12px}th{font-size:11.5px}header{border-radius:14px}.bar{grid-template-columns:93px 1fr 58px;font-size:13px}}@media print{body{background:white}header{background:white;color:black}header p,header strong,.sub{color:black}select,label{display:none}.wrap,header,h2{break-inside:avoid}}
</style></head><body><main><header><small class="sub">LEMMYLEVNİ　 /　 26 ARALIK 2026</small><h1>Sade V4<br>Dört komşu hareket hâlinde</h1>
<p><strong>Karar • V3 korunuyor.</strong> Yeni açılan duvarın güç farkı büyük ölçüde azaldı. Hatalı B katkısı, kesirli hareket ve ani ışık hâlâ risk taşıyor. RX 9070 XT performansı ölçülmedi.</p></header>
<section><div class="cap">01　 /　 YENİ AÇILAN YÜZEYLER</div><h2>Boş duvarın tonu da değişiyor</h2><p>Koşan nesnenin arkasında açıkta kalan pikselleri, aynı duvarın hiç kapanmadığı görüntüyle karşılaştırdım. Dört komşu hesabı ilk görüntüde devre dışı kalıyor, ikincisinde çalışıyordu. Bu da iz gibi görünen bir ton farkı yaratabiliyor.</p>
<h3>İki koddan fazla ayrışan alan</h3>%%BARS%%<p class="note">Kesintisiz vekil ağın 12 koşulu. Yüzde, ilk üç karede karşılaştırılan yüzey içindeki paydır. Ekranın tamamını veya doğrudan ghosting yüzdesini göstermez.</p>
<p>Kademeli yöntem, komşu desteği zayıfsa V3’ün merkez için hesapladığı güç katkısının %38’ini kullanıyor. İlk üç kare ortalaması V3’e yaklaştı. Altı koşulda fark daha yüksek kaldı.</p>%%VIEWS%%<p class="note">Yazılımsal Vulkan • 384 × 216. Birim aksi belirtilmedikçe 8 bit renk kodu. Alan dışındaki değerler ortalama mutlak fark. Ağır koşullarda üç zeminde ilk üç kare boyunca vekil ağ katkısı yapay olarak kesildi. Koyu duvarda kesinti yok.</p></section>
<section><div class="cap">02　 /　 TAZE GEÇİŞ VE TİTREME</div><h2>Hangi geçiş yeni ölçüldü?</h2><p>A ve B sırayla güncelleniyor. Yeni ölçüm ile aynı geçişin eski değeri arasındaki farkı A’da 0,50, B’de 0,25 ile çarptım. Sınırlı A/B büyük farklarda bu ek katkıyı azaltıyor. Görüntüye yapılan toplam ekleme işlem uzayında kanal başına iki kodla sınırlı.</p>
<p><b>%%PANCONCLUSION%%</b></p>%%CAMS%%<p class="note">Sabit şeritler önünde hareketli zemin. Zaman ölçüsü, boş görüntünün iki tam vekil geçişten farkının hareketle hizalanmış kareler arasında ne kadar değiştiğini gösterir. Birim RMS kodu. Kontrol ve açılan yer, nesneli ve boş görüntü arasındaki RMS farkıdır. Boş maske çizgiyle gösterilir. Her iki vekil ağa eşit ağırlık verildi.</p></section>
<section><div class="cap">03　 /　 UZUN CPU SINAMASI</div><h2>Eski B güvenilir görünürse</h2><p>İki sentetik işlev ve iki başlangıç sırası için dört ayrı 2.048 karelik dizi. Düzenli aralıklarla kamera fren yaptı, ışık değişti ve B katkısına bilerek yanlış konumdan renk verildi.</p>%%LONG%%<p>Yeni desenlerdeki sekiz kısa hareket sınamasında A/B düzeltmesi ortalama zamansal hatayı 0,355’ten 0,311’e indirdi. Uzun dizide ise eski B hatasını artırdı. Taze A kendi geçmişiyle uyuşsa bile saklanan B yanlış yüzeyden gelebilir.</p><p class="note">Hedefin üç kez işlendiği sentetik hesap. Tam V3 güven, geçmiş ve yüzey onarımı burada yok. Küçük değerlerin görünürlük eşiği ölçülmedi.</p></section>
<section><div class="cap">04　 /　 SABİT NVIDIA REFERANSI</div><h2>Dört komşunun kazanımı nerede?</h2><p>The Witcher 3’te tek sahne, üç stil ve dokuz JPEG. Ayrılan 32 bölgede stil başına 373.248 piksel. N3, NVIDIA DLL’inin üç kez çalıştırıldığı kayıttır. Düşük RMS daha yakın eşleşmedir.</p>%%NVIDIA%%<p>Yerleşmiş yüzey varsayımında iki başlangıç sırasında da kademeli formül dört komşunun 8 bit sonucunu korudu. Bu, stil açıkken oyunda aynı işlemin etkin olduğunu göstermez. 3.00 ayarı üç tam ağ değerlendirmesi anlamına gelmez.</p><details><summary>Tek geçişli N1 referansını göster</summary>%%N1%%<p>Üç stilde de hata arttı. N3’e yaklaşma genel görüntü kalitesi artışı veya NVIDIA’yla eşitlik anlamına gelmiyor.</p></details></section>
<section><div class="cap">05　 /　 PERFORMANS VE KAPSAM</div><h2>V3’ün sekiz dosyası doğrulandı</h2><p>Üç deney serisinde iki vekil ağla toplam 13.152 Vulkan kare işlemi. Aynı sahnelerin boş eşleri ve yöntem tekrarları dahil. İlk iki seride test edilen 1.00 ve 2.00 örnekleri V3’le birebir eşleşti. Son kamera serisi 3.00’a odaklandı.</p><p>Standart Sade shader’ında statik okuma, yazma ve bariyer sayıları 173, 47 ve 18. Aritmetik komut sayısı V3’te 1.535, kademeli yöntemde 1.570, sınırlı A/B’de 1.575. Fiziksel GPU maliyeti bu sayılardan hesaplanamaz.</p><p>Gerçek Mochi ağı, karşılıklı oynanış kayıtları, RX 9070 XT FPS, %1 düşük FPS, p95/p99 ve giriş gecikmesi ölçümü eksik. Ürün ve kurulum dosyaları korunuyor.</p></section><footer>GitHub koşuları　<a href="https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51989120592">İlk korumalar</a> · <a href="https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51990002268">Duvar</a> · <a href="https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51990700384">Kamera</a><br><a href="https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack">Mochizuki’nin karşılaştırma kayıtları</a></footer></main>
<script>function pick(s){Array.from(s.nextElementSibling.children).forEach((a,i)=>a.hidden=i!==s.selectedIndex)}document.querySelectorAll('select').forEach(pick)</script></body></html>"""
c=pan['fractional']
verdict=f"Kesirli hızlarda sınırlı A/B için zamansal fark {c['temporal']['count']} koşulun {c['temporal']['soft']['above_v3']} tanesinde V3’ten yüksek. Şeritlerin kenarındaki fark ise {c['band']['soft']['above_v3']} koşulda yükseldi."
for k,v in dict(BARS=bars(),VIEWS=views,CAMS=cams,LONG=longtable,NVIDIA=nvidia,N1=n1,PANCONCLUSION=verdict).items():content=content.replace('%%'+k+'%%',v)
assert '%%' not in content
Path(sys.argv[1]).write_text(content)
