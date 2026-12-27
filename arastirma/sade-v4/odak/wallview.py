"""Static offline dashboard sourced from the independently replayed wall CSV."""
import csv,io,json,sys
from pathlib import Path


def build(source):
    dataset={}
    for row in csv.DictReader(io.StringIO(source)):
        key=row.pop('network')+'/'+row.pop('scene')
        name=row.pop('method')
        assert name not in dataset.setdefault(key,{})
        dataset[key][name]={k:float(v)for k,v in row.items()}
    assert len(dataset)==8 and all(len(v)==18 for v in dataset.values())
    encoded=json.dumps(dataset,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
    return TEMPLATE.replace('/*DATA*/',encoded)


TEMPLATE="""<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sade V4 · Açılan zemin</title>
<style>
*{box-sizing:border-box}body{margin:auto;background:#f7f6f1;color:#193536;font:16px/1.52 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1060px;margin:auto;padding:20px 24px 65px}
header,.row{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}header{border-bottom:1px solid #b6c6c0;padding-bottom:16px}
b,select{font-weight:680}.stamp,small{font-size:12px;letter-spacing:.08em;text-transform:uppercase;font-weight:740;color:#006654}
.stamp{padding:6px 10px;background:#d9eee4;border-radius:5px}
h1,h2{line-height:1.13;letter-spacing:-.035em}h1{font-size:clamp(32px,4.8vw,52px);max-width:850px;margin:38px 0 17px}
h2{font-size:24px;margin:30px 0 13px}p{max-width:85ch;margin:8px 0 22px;color:#415e60}
form,section{display:grid;gap:12px;grid-template-columns:repeat(3,minmax(0,1fr))}
form{padding:19px 20px;background:#173b3a;color:white;border-radius:13px}
label{font-size:13px;font-weight:620}select{display:block;margin-top:5px;width:100%;background:white;border:0;padding:11px;border-radius:5px;font:inherit;color:#143934;font-size:16px}
article{background:white;padding:18px 20px;border:1px solid #d3ddd7;border-radius:12px}section{margin-top:14px}
strong{display:block;font-size:29px;letter-spacing:-.03em;margin:4px 0}em{display:inline-block;font-style:normal;font-size:14px;font-weight:700;padding:2px 6px;border-radius:5px}
.bad{color:#943614;background:#fee6d9}.good{color:#005844;background:#dcf5ea}
.scroller{overflow:auto}table{white-space:nowrap;width:100%;border-collapse:collapse;font-size:15px}th,td{text-align:right;padding:10px;border-bottom:1px solid #dfebe5}
th:first-child{text-align:left}thead{color:#456466;font-size:13px}td:nth-child(2),.teal{color:#00765e;font-weight:680}
.met{font-size:14px;color:#435f60}.bars{display:grid;gap:3px;min-width:115px}
.bars span{display:block;height:7px;border-radius:2px;background:#007c67}.bars span+span{background:#526e88}
.blue{color:#445d7a;font-weight:680}.legend{display:flex;gap:15px;font-size:14px;flex-wrap:wrap}
footer{border-top:1px solid #b6c6c0;margin-top:30px;padding-top:16px;font-size:14px}
@media(max-width:670px){main{padding:15px}section,form{grid-template-columns:1fr}article{padding:14px}
h2{font-size:22px}strong{display:inline-block;margin-right:12px;font-size:24px}.met{display:inline-block}form{gap:9px;padding:15px}td,th{padding:8px}#detail .bars{min-width:58px}#detail{font-size:13px}}
</style>
<main><header><b>Sade V4　/　3,00</b><span class="stamp">V3 kullanımda</span></header>
<h1>Karakter çekilince ilk iki karede ne kalıyor?</h1>
<p>Variance, koyu dokuda iki ağda da izi ve dalgalanmayı azalttı. Düz duvarda 60 kare/sn’de iki ağda da dalgalanma arttı. Aşağıda her yöntemi aynı piksel ve karelerde V3 ile karşılaştırabilirsiniz.</p>
<form><label>Yöntem<select id="method"></select></label><label>Vekil ağ<select id="net"><option value="base">İlk ağ</option><option value="alt" selected>İkinci ağ</option></select></label>
<label>Koşul<select id="scene"><option value="flat/walk60">Düz duvar · 60</option><option value="flat/walk30">Düz duvar · 30</option><option value="dark/walk30">Koyu doku · 30</option><option value="dark/rise">Ani aydınlanma</option></select></label></form>
<section id="cards" aria-live="polite"></section>
<h2>İlk altı açık kare</h2><p id="hint"></p>
<article><div class="row"><b>Ortalama mutlak hata · RGB8 kodu</b><div class="legend"><span class="teal" id="tag"></span><span class="blue">V3</span></div></div>
<div class="scroller"><table id="detail"><thead><tr><th>Kare</th><th>Seçim</th><th>V3</th><th>Hata büyüklüğü</th></tr></thead><tbody id="ages"></tbody></table></div></article>
<h2 id="label"></h2><p>Her satır aynı yönteme ait. Yüzdeler V3’e göre hata değişimi. Daha düşük değer daha iyi.</p>
<article class="scroller" tabindex="0"><table><thead><tr><th>Koşul</th><th>İz</th><th>Fark</th><th>Dalgalanma</th><th>Fark</th><th>Renk</th><th>Fark</th></tr></thead><tbody id="all"></tbody></table></article>
<footer><small>Yazılımsal Vulkan · 384 × 216 · 18 yöntem · 144 satır</small>
<p>Her yöntem için olaylı kareden kendi olaysız eşi çıkarıldı. İz altı karedeki ortalama mutlak renk kanalı hatasıdır. Dalgalanma bu hatanın beş ardışık değişiminin RMS değeridir. Hızlı sönme de bu ölçüyü yükseltebilir. Renk, R−G ve B−G farklarındaki hatanın RMS değeridir.</p>
<p>Seçili merkezlerin yerel ölçümleri. Bu verilerden fiziksel ekran kartı performansı, gerçek oyunda gecikme veya hareketli NVIDIA görüntüsüne yakınlık çıkarılamaz. Kabul için tüm ölçütleri tek bir yöntemin sağlaması gerekir.</p></footer></main>
<script>
const data=/*DATA*/, $=k=>document.getElementById(k);
const fmt=(x,n=5)=>x.toLocaleString('tr-TR',{minimumFractionDigits:n,maximumFractionDigits:n});
const name=x=>x[0].toUpperCase()+x.slice(1);
for(const m of Object.keys(Object.values(data)[0]))if(m!='V3')$('method').add(new Option(name(m),m));
$('method').value='variance';
const fields=['trail','temporal_rms','chroma_rms'], labels=['İz','Dalgalanma','Renk hatası'];
function delta(v,b){let x=100*(v/b-1);return '<em class="'+(x>0?'bad':'good')+'">'+(x>0?'+':x<0?'−':'')+'%'+fmt(Math.abs(x),2)+'</em>'}
function update(){
 let m=$('method').value,n=$('net').value,s=$('scene').value,r=data[n+'/'+s],v=r[m],b=r.V3;
 $('tag').textContent=name(m);$('label').textContent=name(m)+' · Tüm koşullar';
 $('cards').innerHTML=fields.map((k,i)=>'<article><small>'+labels[i]+'</small><br><strong>'+fmt(v[k])+'</strong><span class="met">V3 '+fmt(b[k])+'　'+delta(v[k],b[k])+'</span></article>').join('');
 const ids=Array.from({length:6},(_,i)=>'age_'+i),max=Math.max(...ids.flatMap(k=>[v[k],b[k]]),1e-9);
 $('ages').innerHTML=ids.map((k,i)=>'<tr><th>'+(i+1)+'</th><td>'+fmt(v[k])+'</td><td>'+fmt(b[k])+'</td><td><div class="bars"><span style="width:'+v[k]*100/max+'%"></span><span style="width:'+b[k]*100/max+'%"></span></div></td></tr>').join('');
 const ratio=100*(v.age_0+v.age_1)/(6*v.trail);
 $('hint').textContent=fmt(v.centres,0)+' merkez incelendi. Seçilen yöntemde altı karelik mutlak hatanın %'+fmt(ratio,2)+' kadarı ilk iki karede oluştu.';
 $('all').innerHTML=Array.from($('net').options).flatMap(a=>Array.from($('scene').options).map(z=>{
 let row=data[a.value+'/'+z.value],y=row[m];return '<tr><th>'+a.text+' · '+z.text+'</th>'+fields.map(k=>'<td>'+fmt(y[k])+'</td><td>'+delta(y[k],row.V3[k])+'</td>').join('')+'</tr>'
 })).join('');
}
document.querySelector('form').addEventListener('change',update);update()
</script></html>"""


if __name__=='__main__':
    source,target=map(Path,sys.argv[1:])
    target.write_text(build(source.read_text(encoding='utf8')),encoding='utf8')
