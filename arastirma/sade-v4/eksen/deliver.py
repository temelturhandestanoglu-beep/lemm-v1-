"""Offline, independent of scripts and remote assets. Build an archive with the selected baseline controls."""
from pathlib import Path
from narrative import report
from tables import *
import subprocess,html,hashlib,zipfile
from lxml import html as parser
data,texture,dest=map(Path,sys.argv[1:])
text=report()
assert text==(D/'README.md').read_text()
def split(q):
    return subprocess.run(['pandoc','--from=gfm','--to=html5','--wrap=none'],input=q,text=True,capture_output=True,check=True).stdout.replace('<table','<div class="scroll"><table').replace('</table>','</table></div>')
def tab(t):
    rows=[]
    for j,r in enumerate(t):
        tag='th' if j==0 else 'td'
        rows.append('<tr>'+''.join('<'+tag+'>'+html.escape(x)+'</'+tag+'>'for x in r)+'</tr>')
    return '<div class="scroll"><table><thead>'+rows[0]+'</thead><tbody>'+''.join(rows[1:])+'</tbody></table></div>'
def figure(labels,x1,x2,title,legends):
    peak=max(max(x1),max(x2))*1.08
    a,b=legends;colors=['#54738a','#117964']
    items=['<figure><figcaption>'+title+'</figcaption><svg role="img" aria-label="'+title+'" viewBox="0 0 590 '+str(41+len(labels)*58)+'" xmlns="http://www.w3.org/2000/svg"><g font-family="system-ui" font-size="16">']
    for i,k in enumerate((a,b)):
        x=109+184*i
        items.append(f'<rect x="{x}" y="5" width="12" height="12" fill="{colors[i]}"/><text x="{x+19}" y="18" fill="#172d43">{k}</text>')
    for j,tag in enumerate(labels):
        y=35+58*j
        items.append(f'<text x="0" y="{y+26}" fill="#1e344a">{tag}</text>')
        for i,value in enumerate([x1[j],x2[j]]):
            w=390*value/peak
            h=y+20*i
            items.append(f'<rect x="109" y="{h}" width="{w:.2f}" height="15" fill="{colors[i]}"/><text x="{w+116:.2f}" y="{h+13}" fill="#1e344a">{num(value)}</text>')
    return ''.join(items)+'</g></svg></figure>'
a,b=wire(1),wire(20)
sums=lambda i:[sum(fields(s,g)['new_over1'][i] for g in regions) for s in suites]
chart1=figure(['Dikey','Yatay','Çapraz'],sums(1),sums(20),'V3 sabitken bir kodu aşan yeni renk adımları',('Glide','Shield'))
chart2=figure(['Dikey iç','Dikey dış','Yatay iç','Yatay dış','Çapraz iç','Çapraz dış'],wire(0)['step'],b['step'],'Kareler arası renk adımı · ortalama RMS',('V3','Shield'))
chart3=figure(['Düz','Doku 8','Doku 16','Doku 32'],*[[get('terrain')['groups'][f'{t}/2']['fp16_rgb8']['empty']['new_over1'][i]for t in (0,8,16,32)]for i in [19,20]],'İki komşu değiştiğinde bir kodu aşan yeni adımlar',('Prism','Shield'))
chart4=figure([str(i)+'. kare' for i in range(1,7)],*[[get('scores')['dark_walk'][m]['age'+str(i)]['avg']for i in range(1,7)]for m in ('V3','shield')],'Açılan koyu doku · ilk altı karede kalan iz',('V3','Shield'))
header,rest=text.split('\n## ',1)
body=split('## '+rest)
chunks=body.split('</table></div>')
assert len(chunks)==9
body=chunks[0]+''.join('</table></div>'+{1:chart2,2:chart1,3:chart3,6:chart4}.get(j,'')+v for j,v in enumerate(chunks[1:],1))
panel='<h2>20 yöntem ve V3 kontrolü</h2><p>Her satırda aynı koşullar kullanıldı. Vulkan tabloları 8 bit renk kodunda ortalamayı ve V3’ten daha yüksek hata görülen koşul sayısını verir. Tablolar yatay kaydırılabilir. En sondaki listeler, daha düşük bir ortalamaya rağmen kötüleşen ölçümleri de içerir.</p>'
for title,t in {**lead(),**extras()}.items():
    panel+='<details><summary>'+title+'</summary>'+tab(t)+'</details>'
panel+='<h2>Gerilemeler</h2><p>İlk sayı gerileme sayısı, ikinci sayı o ölçü için değerlendirilen örnek sayısıdır. Aynı olay birden çok ölçümü etkileyebilir. Ham alan adları tekrar deneyindeki kayıtlarla aynıdır.</p>'
for m,rows in screen().items():
    panel+='<details><summary>'+label(m)+'</summary>'+tab([['Ölçüm','Gerileme','Toplam']]+[[k,str(v),str(n)]for k,(v,n) in rows.items()])+'</details>'
css="""*{box-sizing:border-box}body{margin:0;font:16px/1.58 system-ui,sans-serif;background:#f1f4f6;color:#183146}main{max-width:1010px;margin:auto;padding:24px}header{color:#fff;background:#123149;padding:28px;border-radius:15px}h1,h2{line-height:1.17;letter-spacing:-.025em}h1{font-size:clamp(28px,5vw,45px);margin:.36em 0}h2{font-size:25px;margin:1.5em 0 .5em}a{color:#006753}header a{color:#afe9d8}header p:last-child{margin-bottom:0}summary:focus-visible{outline:3px solid #007963}h3{line-height:1.24}strong{font-weight:700}#icindekiler{margin-top:1.2em}.tag{font-size:12px;letter-spacing:.12em;font-weight:650;color:#afe9d8}p,li{overflow-wrap:anywhere}header p{max-width:860px}li{margin-bottom:.5em}.scroll,pre{overflow-x:auto}details{margin:8px 0;background:white;border-radius:11px;padding:.83em 1em}summary{font-weight:670;cursor:pointer}details[open] summary{margin-bottom:12px}table{font-size:14px;font-variant-numeric:tabular-nums;background:white;text-align:right;border-collapse:collapse;width:100%}td,th{padding:8px 10px;white-space:nowrap;border-bottom:1px solid #dfe4e8}th{background:#dae5ec}td:first-child,th:first-child{position:sticky;left:0;text-align:left;font-weight:650;background:#f6f9fa}tr:hover td{background:#e3f1ee}small{font-size:11px;display:block}.ok{color:#006751}.bad{color:#a43e10}footer{margin-top:2em;font-size:13px;color:#486074}svg{display:block;max-width:100%;height:auto;width:100%}.plot{padding:12px;border-radius:12px;background:white}.plot h3{margin:.3em 0 0;font-size:17px}.plot p{margin:0 0 8px;color:#4b6273;font-size:13px}@media(max-width:700px){main{padding:12px}header{padding:19px}table{font-size:13px}details{padding:11px}}"""
css+="figure{margin:20px 0;padding:18px;background:#fff;border-radius:12px}figure svg{display:block;width:100%;max-width:670px;margin:14px auto}figcaption{font-size:17px;font-weight:700}tr:has(td:first-child){font-variant-numeric:tabular-nums}summary{overflow-wrap:anywhere}h1{line-height:1.2}header p{color:#e1eef5}a{overflow-wrap:anywhere}details{break-inside:avoid}table{font-variant-numeric:tabular-nums}main{min-width:0}"
page='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Sade V4 · Eksen · 3.00 araştırması</title><style>'+css+'</style></head><body><main><header><div class="tag">LEMMYLEVNI　 /　 SADE V4　 /　 3.00</div>'+split(header)+'</header>'+body+panel+'<footer>27 Aralık 2026　·　Yazılımsal ölçüm　·　V3 korundu</footer></main></body></html>'
tree=parser.fromstring(page)
assert len(tree.xpath('//svg'))==4 and len(tree.xpath('//h1'))==1
assert len(tree.xpath('//details'))>=45
assert not tree.xpath('//script|//iframe|//img|//link|//object')
assert 'NaN' not in page and 'TODO' not in page
for j,table in enumerate(tree.xpath('//table')):
    rows=[[c.text_content().strip()for c in r.xpath('./td|./th')]for r in table.xpath('.//tr')]
    assert len(set(map(len,rows)))==1 and len(rows)>1
    if j<8:
        ref=list(lead().values())[j]
        assert rows[0]==ref[0]
        assert all(row in ref for row in rows[1:])
out=dest/'Sade-V4-Eksen.html'
out.write_text(page)
files={out.name:out,'TEKRAR.md':D/'HOW.md'}
for pattern in ('*.py','*.md','*.sh','evidence/*.json','evidence/*.txt','static/*/*.json'):
    for v in D.glob(pattern):files['eksen/'+str(v.relative_to(D))]=v
for pattern in ['omuz/*.py','omuz/*.sh','omuz/*.md','omuz/evidence/fourth-*.txt','omuz/evidence/*.json','yuvarlak/records.py', 'yuvarlak/make.py', 'yuvarlak/second.py', 'yuvarlak/third.py', 'yuvarlak/fourth.py', 'yuvarlak/fifth.py', 'yuvarlak/hue.py', 'yuvarlak/evidence/fifth-*.txt', 'yuvarlak/evidence/component.json', 'yuvarlak/evidence/channel_exposure.json', 'yuvarlak/evidence/channel_transitions.json', 'yuvarlak/evidence/directional.json', 'yuvarlak/evidence/flicker.json', 'yuvarlak/evidence/still.json', 'yuvarlak/evidence/continuous.json', 'yuvarlak/evidence/colour_stress.json', 'yuvarlak/evidence/realtex.json', 'yuvarlak/evidence/noise.json', 'yuvarlak/evidence/cost.json']+['ayrim/records.py', 'ayrim/evidence/fourth-*.txt', 'ayrim/make.py', 'ayrim/second.py', 'ayrim/third.py', 'ayrim/fourth.py', 'ayrim/evidence/still.json', 'ayrim/evidence/continuous.json', 'ayrim/evidence/realtex.json', 'ayrim/evidence/noise.json', 'ayrim/evidence/colour_stress.json', 'ayrim/evidence/flicker.json', 'ayrim/evidence/cost.json', 'ayrim/evidence/directional.json']+['bagimsiz/evidence/second-*.txt','bagimsiz/records.py','bagimsiz/directional.py','bagimsiz/DIRECTIONAL.md','bagimsiz/independent.py','bagimsiz/make.py','bagimsiz/second.py','bagimsiz/third.py','bagimsiz/fourth.py','bagimsiz/evidence/still.json','bagimsiz/evidence/flicker.json','bagimsiz/evidence/realtex.json','bagimsiz/evidence/continuous.json','bagimsiz/evidence/noise.json','bagimsiz/evidence/colour_stress.json','bagimsiz/evidence/cost.json','bagimsiz/evidence/directional.json','denge/*.py','denge/*.inc','denge/REVERSAL.md','denge/FLICKER.md','denge/evidence/center-*.txt','denge/evidence/colour.json','denge/evidence/cost.json','denge/evidence/realtex.json','denge/evidence/flicker.json','v3.sha256','lab/make.py','lab/test.cpp','koruma/make.py','koruma/model.py','koruma/follow.cpp','koruma/settled.py','koruma/pins.json','koruma/pan.cpp','koruma/read_ci.py','koruma/read_pan.py','koruma/shadercheck.py','koruma/quiet/quiet.py','koruma/quiet/longtest.py','bkontrol/measure.py','bkontrol/mixmake.py','bkontrol/make.py','bkontrol/inject.cpp','bkontrol/mix.py','bkontrol/anchor.py','bkontrol/band.json','bkontrol/methods.py','bkontrol/endurance.py','bkontrol/evidence/mix-*.txt','isik/*.py','isik/after.cpp','isik/advance-long.json','isik/finalgrid.json','isik/picture.json','isik/evidence/texture-*.txt','isik/evidence/late-*.txt']:
    for v in D.parent.glob(pattern):
        if v.name!='deliver.py' and (v.parent.name!='evidence' or v.parent.parent.name!='omuz' or v.name.startswith('fourth-') or v.stem in ('filament','transverse','still','exposure','transitions','spectrum','noise','colour_stress','continuous','flicker','realtex')):files[str(v.relative_to(D.parent))]=v
files['TEKRAR.md']=D/'HOW.md'
for name,sha in json.loads((D.parent/'koruma/pins.json').read_text()).items():
    assert hashlib.sha256((data/name).read_bytes()).hexdigest()==sha
    files['eksen/data/'+name]=data/name
for name in ['LICENSE','sources.json']+[v['path'] for v in get('realtex')['inputs']]:files['eksen/textures/'+name]=texture/name
archive=dest/'Sade-V4-Eksen-Deneyleri.zip'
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
