"""Render an offline report and a private, reproducible research archive."""
from pathlib import Path
from results import D,load,report
import sys,html,subprocess,hashlib,json,zipfile
from lxml import html as parser
data,texture,dest=map(Path,sys.argv[1:])
stats=report()
from compare import compare
cmp=compare()
image=load('images')
stress=load('colour_stress')
noise=load('noise')
f=load('flicker')
ab=load('balance_ablation')
real=load('realtex')
lng=load('continuous')
cost=load('cost')
jitter=load('sensitivity')
clip=load('clamp')
names=list(stats['dark'])
tr=lambda m:dict(V3='V3',v3='V3',hybrid='İlk hibrit',balance='Balance').get(m,m.capitalize())
def val(x,n=4):return f'{x:.{n}f}'.replace('.',',')
def cell(t):
    m=t['V3']['worse']
    mark='bad' if m else 'ok'
    return f'<b>{val(t["avg"])}</b><small class="{mark}">{m}/{t["n"]} gerileme</small>'
def tab(head,rows):
    def row(arr,k):return '<tr>'+''.join(f'<{k}>'+str(x)+f'</{k}>' for x in arr)+'</tr>'
    return '<div class="scroll"><table><thead>'+row(head,'th')+'</thead><tbody>'+''.join(row(r,'td') for r in rows)+'</tbody></table></div>'
def detail(label,table,show=False):
    return '<details'+(' open' if show else '')+'><summary>'+label+'</summary>'+table+'</details>'
def grid(title,gs,show=False):
    return detail(title,tab(['Yöntem']+[z[2] for z in gs],[[tr(m)]+[cell(stats[g][m][key]) for g,key,_ in gs] for m in names]),show)
def ages(group,title):
    return detail(title,tab(['Yöntem']+[f'{i}. kare' for i in range(1,7)],[[tr(m)]+[val(stats[group][m]['age'+str(i)]['avg']) for i in range(1,7)] for m in names]))
def matrix(title,source,cols,show=False):
    return detail(title,tab(['Yöntem']+[name for name,_ in cols],[[tr(m)]+[val(v[i],5) for _,v in cols] for i,m in enumerate(source)]),show)
def split(source):
    return subprocess.run(['pandoc','--from=gfm','--to=html5'],input=source,text=True,capture_output=True,check=True).stdout.replace('<table','<div class="scroll"><table').replace('</table>','</table></div>')
txt=(D/'README.md').read_text()
header,rest=txt.split('\n## ',1)
doc=split(header)
body=split('## '+rest)
panel='<h2>Ayrıntılı sonuçlar</h2><p>Vulkan tablolarında üst satır ortalamayı, alt satır hatanın V3’ü geçtiği koşul sayısını verir. Örneğin 1/4, dört koşuldan birinde gerileme olduğunu gösterir. Kırmızı sayı gözle fark edilebilirlik eşiği belirtmez. Tablolar yatay kaydırılabilir.</p>'
panel+=grid('Düz koyu duvar · 8 koşul',[('dark','trail','İz'),('dark','fluct','Dalgalanma'),('dark','control','Kontrol'),('dark','chroma','Renk'),('dark','area','Alan oranı')],True)
groups=[('flat_walk','Düz koyu'),('dark_walk','Dokulu koyu'),('tint_walk','Renk farkı kademeli'),('mid_walk','Orta ton'),('colour_walk','Renkli'),('light','Tüm ışık dönüşleri'),('dark_rise','Koyudan aydınlığa'),('rise','Aydınlanma'),('fall','Kararma'),('flash5','Parlama 5'),('flash6','Parlama 6')]
for g,t in groups:
    panel+=grid(t+' · eşlenmiş 6 kare',[(g,c,l) for c,l in [('first','İlk kare'),('first6','Ortalama'),('temporal','Değişim RMS'),('away','Büyüme'),('reborn','Geri dönen oran'),('reborn2','Tekrar >2 oranı'),('chroma','Renk RMS'),('area2','Alan oranı')]])
panel+=grid('Hata eklenmiş B ve kesirli hareket',[('inside','rmse','Hatalı merkez'),('spill','rmse','Dış şerit'),('outside','rmse','Uzak alan'),('pan','temporal','Kayma'),('pan','stop','Duruş')])
panel+=grid('İlk ışık testi ve hiç örtülmeyen duvar',[('effects','near1','Işık 1'),('effects','near2','Işık 2'),('intact','trail','Duvar'),('intact','fluct','Değişim'),('intact','control','Kontrol')])
panel+='<h2>İzin zamana göre değişimi</h2><p>Aynı piksellerin ortalama mutlak hatası. Ortalama azalsa bile bazı piksellerde iz geri dönebilir.</p>'
panel+=''.join(ages(k,n) for k,n in groups)
panel+='<h2>Işık dönüşü ve tekil sonuçlar</h2><p>24 satırdan aynı sonucu veren altı tekrar çıkarıldı. İlk iki karedeki sayılar V3’e göre gerileme adedidir. En büyük artış, daha iyi olduğu bütün koşullarda sıfır olarak gösterilir.</p>'
panel+=detail('18 karşılaştırma · iki kareyi ayır',tab(['Yöntem','İlk kare','İkinci kare','Ort. fark','Kötü sonuç','En büyük artış','Büyüme arttı'],[
 [tr(m),len(c['lightUnique']['age1']),len(c['lightUnique']['age2']),val(c['d18'],5),c['d18bad'],val(max([0]+[q['delta'] for q in c['lightUnique']['first6']]),5),len(c['lightUnique']['away'])] for m,c in cmp.items()]),True)
panel+=grid('24 kayıt · ışık dönüşü', [('light',k,v) for k,v in [('age1','1. kare'),('age2','2. kare'),('first6','Ort. fark'),('temporal','Değişim RMS'),('away','Büyüme')]])
panel+='<h2>Sabit karede ayrıntı</h2><p>Üç stilin her birinde aynı fotoğraftan dört ayrı grup, her grupta 32 bölge ölçüldü. Hedefe göre hatanın ilk hibriti geçtiği grup sayısı aşağıda. N1 tek, N3 üç değerlendirmeli referans. Yatay sütunu iki komşu koyu piksel arasındaki farkı ölçer.</p>'
panel+=detail('İlk hibritten daha yüksek hata · 12 grup',tab(['Yöntem','N3','Koyu N3','Koyu renk','Kenar','Yatay','N1','Kötü bölge / 384'],[[tr(m)]+[c['static'][k] for k in ('N3','dark','color','edge','horizontal','N1')]+[c['worseTiles']] for m,c in cmp.items()]))
for style,sets in image.items():
    for grp,im in sets.items():
        panel+=detail(style.title()+' · grup '+grp+' · 32 bölge',tab(['Yöntem','N3','Koyu N3','Koyu renk','Kenar','Yatay','N1','Kötü bölge'],[[tr(m)]+[val(v[k],5) for k in ('N3','dark','color','edge','horizontal','N1')]+[v['worse']] for m,v in im.items()]))
panel+='<h2>Tek kodluk değişime duyarlılık</h2><p>V3 tabanı sabitken yalnız ek düzeltme. Her konumda iki işaret ve üç kanal içinden en büyük mutlak değişim. Komşu sayısı dörttür. P99, ölçümlerin yüzde 99’unu kapsayan eşiği gösterir.</p>'
for style,s in jitter.items():
    for band,z in s.items():
        panel+=detail(style.title()+' · '+band+' katkısı · 50.244 merkez',tab(['Yöntem','Merkez P99','Merkez en çok','1 üstü','Komşu RMS','Komşu en çok'],[[tr(m),val(x['all']['center']['p99']),val(x['all']['center']['max']),x['all']['center']['over1'],val(x['all']['near']['rms']),val(x['all']['near']['max'])]for m,x in z.items()]))
panel+=detail('Soft sınırlaması · CPU deneyi, 1,50 değeri Guard',tab(['Sınır','En büyük fark','1 üstü','N3 geçti / 12','Koyu geçti / 12','Renk geçti / 12','Işık geriledi / 18'],[
 ['Yok' if k=='soft' else val(clip['limits'][k],2),val(s['max'],5),s['over1'],s['static']['N3'],s['static']['dark'],s['static']['color'],s['predicted_worse']] for k,s in clip['summary'].items()]))
panel+='<h2>CPU denemeleri</h2><p>İki vekil işlev ve iki geçiş sırası. Bu ölçümlerde tam komşu desteği varsayıldı. Kısmi örtülme ve duvar onarımı Vulkan denemelerinde ayrıca sınandı. Büyüme, sıfırdan uzaklaşan hata miktarıdır. Geçiş RMS ve toplam hata ile birlikte değerlendirilir.</p>'
panel+=matrix('Balance · ağırlığı ayrı ayrı sabitleme',ab['names'],[(n,ab['mean'][k]) for n,k in [('Artış','away'),('Hata RMS','level'),('RGB8 artış','rounded_away')]])
for title,d,keys in [('Yapay yüzeyler',f,['small','sat','pan38','brake','sweep','flashA','moving']),('Çapraz hareket ve renk',stress,['sat_dark','sat_mid','sat_bright','hue_dark','pan_xy','mix_xy','flash_xy']),('Beş kaynak görüntüsü',real,['pan38','brake','flashA','moving'])]:
    for met,nam in [('away','Artış'),('rounded_away','RGB8 artış'),('level','Hata RMS'),('step','Geçiş RMS')]:
        panel+=matrix(title+' · '+nam,d['names'],[(k,(next(iter(d['mean'][k].values())) if d is not real else d['mean'][k])[met]) for k in keys])
for met,label in [('out_step','Çıkış değişimi'),('gradient','Yatay fark hatası'),('away','Artış'),('level','Hata RMS')]:
    panel+=matrix('Gürültü · '+label,noise['names'],[(k,noise['mean'][k][met]) for k in ['mono','rgb','sparse','faint','line','sat8','pan8','line8','steps','dither']])
panel+=matrix('16.384 adım · RMS',lng['methods'],[(k,lng['mean'][k]) for k in ['moving','brake','flash','B_affected','B_halo','A_affected','A_halo']])
panel+=detail('SPIR-V · süre ölçümü yok',tab(['Yöntem','Okuma','Yazma','Bariyer','Matematik','Dal','Toplam'],[[tr(m)]+[r['perf'][k] for k in ('image_reads','image_writes','barriers','math','branches','total')] for m,r in cost.items()]))
css="""*{box-sizing:border-box}body{margin:0;font:16px/1.58 system-ui,sans-serif;background:#f1f4f6;color:#183146}main{max-width:1010px;margin:auto;padding:24px}header{color:#fff;background:#123149;padding:28px;border-radius:15px}h1,h2{line-height:1.17;letter-spacing:-.025em}h1{font-size:clamp(28px,5vw,45px);margin:.36em 0}h2{font-size:25px;margin:1.5em 0 .5em}a{color:#006753}header a{color:#afe9d8}header p:last-child{margin-bottom:0}summary:focus-visible{outline:3px solid #007963}h3{line-height:1.24}strong{font-weight:700}#icindekiler{margin-top:1.2em}.tag{font-size:12px;letter-spacing:.12em;font-weight:650;color:#afe9d8}p,li{overflow-wrap:anywhere}header p{max-width:860px}li{margin-bottom:.5em}.scroll,pre{overflow-x:auto}details{margin:8px 0;background:white;border-radius:11px;padding:.83em 1em}summary{font-weight:670;cursor:pointer}details[open] summary{margin-bottom:12px}table{font-size:14px;font-variant-numeric:tabular-nums;background:white;text-align:right;border-collapse:collapse;width:100%}td,th{padding:8px 10px;white-space:nowrap;border-bottom:1px solid #dfe4e8}th{background:#dae5ec}td:first-child,th:first-child{position:sticky;left:0;text-align:left;font-weight:650;background:#f6f9fa}tr:hover td{background:#e3f1ee}small{font-size:11px;display:block}.ok{color:#006751}.bad{color:#a43e10}footer{margin-top:2em;font-size:13px;color:#486074}svg{display:block;max-width:100%;height:auto;width:100%}.plot{padding:12px;border-radius:12px;background:white}.plot h3{margin:.3em 0 0;font-size:17px}.plot p{margin:0 0 8px;color:#4b6273;font-size:13px}@media(max-width:700px){main{padding:12px}header{padding:19px}table{font-size:13px}details{padding:11px}}"""
def plot(group='dark_walk'):
    keys=['V3','balance','guard','plain']
    palette=['#425368','#966324','#1c60ad','#007963']
    pts=[[stats[group][m]['age'+str(i)]['avg'] for i in range(1,7)]for m in keys]
    limit=max(max(v) for v in pts)*1.06
    h='<div class="plot"><h3>Dokulu koyu duvar</h3><p>Cisim çekildikten sonra aynı piksellerdeki ortalama mutlak fark</p><svg viewBox="0 0 550 235" role="img" aria-label="Altı kare boyunca hata"><g font-family="system-ui" font-size="12" fill="#46596c">'
    if group=='dark_rise':
        h=h.replace('Dokulu koyu duvar','Koyu yüzey aydınlanırken').replace('Cisim çekildikten sonra aynı piksellerdeki ortalama mutlak fark','Aynı girdiye geçtikten sonra eski ışık geçmişinin etkisi')
    for i in range(5):
        py=190-i*36
        h+=f'<path d="M48 {py}H530" stroke="#dbe5eb"/><text x="4" y="{py+4}">{val(i*limit/4,2)}</text>'
    for i in range(6):h+=f'<text x="{51+91*i}" y="214" text-anchor="middle">{i+1}</text>'
    for j,(m,arr,col) in enumerate(zip(keys,pts,palette)):
        pos=[(51+91*i,190-144*v/limit) for i,v in enumerate(arr)]
        path=' '.join(f'{x},{y:.2f}' for x,y in pos)
        h+=f'<text x="{45+124*j}" y="22" fill="{col}" font-size="14" font-weight="bold">{tr(m)}</text><polyline points="{path}" fill="none" stroke="{col}" stroke-width="2.4"/>'
        for x,y in pos:h+=f'<circle cx="{x}" cy="{y:.2f}" r="3" fill="{col}"/>'
    return h+'</g></svg></div>'
page='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Sade V4 · Işık dönüşü ve kararlılık</title><style>'+css+'</style></head><body><main><header><div class="tag">LEMMYLEVNI　 /　 SADE V4　 /　 3.00</div>'+doc+'</header>'+body.replace('</table></div>','</table></div><br>'+plot(),1)+plot('dark_rise')+panel+'<footer>26 Aralık 2026　·　Yazılımsal sınama　·　V3 korundu</footer></main></body></html>'
tree=parser.fromstring(page)
assert len(tree.xpath('//h1'))==1 and not tree.xpath('//script') and len(tree.xpath('//details'))>=30
assert len(tree.xpath('//polyline'))==8 and len(tree.xpath('//circle'))==48
for t in tree.xpath('//table'):
    a=[len(r.xpath('./td|./th')) for r in t.xpath('.//tr')]
    assert min(a)==max(a) and len(a)>1
assert 'NaN' not in page and 'TODO' not in page
out=dest/'Sade-V4-Kararlilik.html'
out.write_text(page)
files={'Sade-V4-Kararlilik.html':out}
for ext in ('*.py','*.md','*.sh','*.inc','*.cpp','evidence/*.txt','evidence/*.json','static/*/*.json'):
    for v in D.glob(ext):files['kararli/'+str(v.relative_to(D))]=v
for pattern in ['denge/*.py','denge/*.inc','denge/REVERSAL.md','denge/FLICKER.md','denge/evidence/center-*.txt','denge/evidence/colour.json','denge/evidence/cost.json','denge/evidence/realtex.json','denge/evidence/flicker.json','v3.sha256','TEKRAR.md','lab/make.py','lab/test.cpp','koruma/make.py','koruma/model.py','koruma/follow.cpp','koruma/settled.py','koruma/pins.json','koruma/pan.cpp','koruma/read_ci.py','koruma/read_pan.py','koruma/shadercheck.py','koruma/quiet/quiet.py','koruma/quiet/longtest.py','bkontrol/measure.py','bkontrol/mixmake.py','bkontrol/make.py','bkontrol/inject.cpp','bkontrol/mix.py','bkontrol/anchor.py','bkontrol/band.json','bkontrol/methods.py','bkontrol/endurance.py','bkontrol/evidence/mix-*.txt','isik/*.py','isik/after.cpp','isik/advance-long.json','isik/finalgrid.json','isik/picture.json','isik/evidence/texture-*.txt','isik/evidence/late-*.txt']:
    for v in D.parent.glob(pattern):
        if v.name!='deliver.py':files[str(v.relative_to(D.parent))]=v
for name,sha in json.loads((D.parent/'koruma/pins.json').read_text()).items():
    assert hashlib.sha256((data/name).read_bytes()).hexdigest()==sha
    files['kararli/data/'+name]=data/name
for name in ['LICENSE','sources.json']+[v['path'] for v in real['inputs']]:files['kararli/textures/'+name]=texture/name
archive=dest/'Sade-V4-Kararlilik-Deneyleri.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
    checks=''
    for k,v in sorted(files.items()):
        z.write(v,k)
        checks+=hashlib.sha256(v.read_bytes()).hexdigest()+'  '+k+'\n'
    z.writestr('SHA256SUMS',checks)
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for line in z.read('SHA256SUMS').decode().splitlines():
        h,n=line.split('  ',1)
        assert hashlib.sha256(z.read(n)).hexdigest()==h
print('archive entries',len(files)+1,'size',archive.stat().st_size,'html',out.stat().st_size,'tables',len(tree.xpath('//table')))
