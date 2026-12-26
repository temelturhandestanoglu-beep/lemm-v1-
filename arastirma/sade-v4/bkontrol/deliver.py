"""Build the offline report with the original unmodified reference and archive."""
from pathlib import Path
import subprocess,hashlib,json,base64,sys,zipfile
h=Path(__file__).resolve().parent
data=Path(sys.argv[1]);dest=Path(sys.argv[2])
kor=h.parent/'koruma'
pins=json.loads((kor/'pins.json').read_text())
for n,d in pins.items():assert hashlib.sha256((data/n).read_bytes()).hexdigest()==d
img=base64.b64encode((data/'witcher3_standard_3pass.jpg').read_bytes()).decode('ascii')
report=subprocess.check_output(['pandoc','-f','gfm','-t','html','--wrap=none',str(h/'README.md')],text=True)
opening=report.split('<h2',1)[0]
other=report[len(opening):]
source="""<section><div class="cap">ÖZGÜN KARŞILAŞTIRMA　 /　 STANDARD</div><h2>Witcher 3 referansını incele</h2>
<p>Kaynak görselin üç sütunu arasında geçiş yapabilirsin. Sağdaki NVIDIA üç geçişi bu çalışmadaki N3 hedefi. Buradaki görüntüler Mochizuki’nin yayımladığı kayıttan geliyor. V4 adayları aşağıdaki sayısal ölçümlerde yer alıyor.</p>
<div class="viewer">
<input type="radio" name="frame" id="x"><label for="x">İşlemsiz</label>
<input type="radio" name="frame" id="a"><label for="a">AMD · 3</label>
<input type="radio" name="frame" id="n" checked><label for="n">NVIDIA · 3</label>
<div class="ref"><img src="data:image/jpeg;base64,%%JPG%%" alt="Standard kaynak kaydının seçili sütunu" width="5760" height="1170"></div></div></section>""".replace('%%JPG%%',img)
scores=json.loads((h/'evidence/scores.json').read_text())
boxes='<div class="boxes">'
for label,key in [('İki kodu aşan alan','area'),('Ortalama fark','trail'),('Renk farkı','chroma')]:
    boxes+='<div class="block"><strong>'+label+'</strong>'
    for method,name,c in [('V3','V3','#23756f'),('raw','İlk','#b68a51'),('hybrid','Hibrit','#635ba1')]:
        v=scores['wall']['intact']['mean'][method][key]
        high=max(vv[key] for vv in scores['wall']['intact']['mean'].values())
        text=('%'+format(100*v,'.2f') if key=='area' else format(v,'.3f')).replace('.',',')
        boxes+=f'<div class="bar"><span>{name}</span><div><i style="background:{c};width:{v/high*100:.3f}%"></i></div><b>{text}</b></div>'
    boxes+='</div>'
boxes+='</div><p class="note">Aynı üç zemin, iki hız ve iki vekil ağ. Her grafiğin kendi ölçeği var. Düşük değer daha iyi. “İlk” etiketi önceki dört komşu yöntemini gösterir.</p>'
css="""body{margin:0;background:#f4f4ee;color:#183433;font:16px/1.58 system-ui,sans-serif}*{box-sizing:border-box}main{max-width:950px;margin:auto;padding:24px}header{background:#123438;color:#fdfbf5;padding:30px;border-radius:16px}header p{color:#daece7}h1,h2{line-height:1.15;letter-spacing:-.03em;text-wrap:balance}h1{font-size:clamp(31px,5vw,49px);margin:0}h2{font-size:26px;margin:33px 0 15px;border-top:1px solid #bbcbc5;padding-top:24px}a{color:#116a61}p,li{overflow-wrap:anywhere}li{margin:.7em 0}section{background:white;padding:19px;margin-top:23px;border-radius:14px}section h2{border:0;padding:0;margin:8px 0}.cap,.note{font-size:13px;color:#365c54}.boxes{display:grid;gap:10px;grid-template-columns:repeat(3,1fr);margin:20px 0 12px}.block{background:#fff;padding:15px;border-radius:12px}.bar{display:grid;grid-template-columns:48px 1fr 57px;font-size:14px;align-items:center;gap:5px;padding-top:6px;font-variant-numeric:tabular-nums}.bar div{border-radius:4px;background:#edefeb}.bar i{border-radius:4px;display:block;height:11px}.bar b{text-align:right}.viewer{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;position:relative}.viewer input{position:absolute;opacity:0;width:1px;height:1px}.viewer label{cursor:pointer;background:#e3eeeb;border-radius:7px;padding:8px;text-align:center}.viewer input:checked+label{background:#1b5759;color:white}.viewer input:focus-visible+label{outline:3px solid #be7747}.ref{margin-top:6px;grid-column:1/-1;overflow:hidden;position:relative;aspect-ratio:1920/978;border-radius:6px}.ref img{width:300%;height:auto;position:absolute;left:0;top:-19.6319%}#a:checked~.ref img{left:-100%}#n:checked~.ref img{left:-200%}table{width:100%;font-variant-numeric:tabular-nums;border-collapse:collapse;background:white}th,td{padding:10px 7px;border-bottom:1px solid #dce3df}th{background:#dcebe6}pre{overflow:auto;padding:12px;background:#e3ece7;border-radius:10px}code{font-size:13px}ol,ul{padding-left:1.5em}@media(max-width:740px){main{padding:12px}.boxes{grid-template-columns:1fr}header,section{padding:17px}label{font-size:13px}.viewer label{padding:9px 1px}table{display:block;overflow:auto;font-size:13px}h2{font-size:23px}}"""
html='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sade V4 | B geçmişi</title><style>'+css+'</style></head><body><main><header>'+opening+'</header>'+boxes+source+other+'</main></body></html>'
assert len(html)>len(img)+5000 and '%%' not in html and 'NaN' not in html.replace(img,'')
assert base64.b64decode(html.split('base64,')[1].split('"')[0])==(data/'witcher3_standard_3pass.jpg').read_bytes()
assert html.count('type="radio"')==3 and html.count('class="bar"')==9
out=dest/'Sade-V4-B-Kontrol.html';out.write_text(html)
files={}
for pattern in ('*.py','*.md','*.json','*.cpp','*.sh','evidence/*.txt','evidence/*.json','static/*/*.json'):
    for f in h.glob(pattern):files['bkontrol/'+str(f.relative_to(h))]=f
for pat in ['v3.sha256','ON-KAYIT.md','lab/make.py','lab/test.cpp','koruma/PLAN.md','koruma/make.py','koruma/model.py','koruma/follow.cpp','koruma/settled.py','koruma/pins.json','koruma/pan.cpp','koruma/read_ci.py','koruma/read_pan.py','koruma/shadercheck.py','koruma/evidence/*.txt','koruma/quiet/quiet.py','koruma/quiet/longtest.py']:
    for f in h.parent.glob(pat):files[str(f.relative_to(h.parent))]=f
for n in pins:files['bkontrol/data/'+n]=data/n
archive=dest/'Sade-V4-B-Kontrol-Deneyleri.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
    sums=''
    for name,f in sorted(files.items()):
        z.write(f,name)
        sums+=hashlib.sha256(f.read_bytes()).hexdigest()+'  '+name+'\n'
    z.writestr('SHA256SUMS',sums)
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for line in z.read('SHA256SUMS').decode().splitlines():
        digest,n=line.split('  ')
        assert hashlib.sha256(z.read(n)).hexdigest()==digest
print('verified',len(files)+1,archive.stat().st_size,out.stat().st_size)
