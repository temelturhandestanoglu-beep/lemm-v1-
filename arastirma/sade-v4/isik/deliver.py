"""Render a Turkish offline comparison and a self-checking evidence archive."""
from pathlib import Path
import subprocess,sys,hashlib,json,zipfile,html
from lxml import html as parser
from check import load,D
data=Path(sys.argv[1]);dest=Path(sys.argv[2])
def fmt(x,n=3):return f"{x:.{n}f}".replace('.',',')
scores=load('evidence/scores')
ages=load('evidence/ages')
image=load('evidence/detail')
cost=load('evidence/cost')
cpu=load('evidence/cpu')
methods=list(scores['dark'])
names=dict(hybrid='Hibrit',V3='V3')
def name(m):return names.get(m,m)
def table(head,rows):
    def row(v,tag='td'):return '<tr>'+''.join('<'+tag+'>'+str(t)+'</'+tag+'>' for t in v)+'</tr>'
    return '<div class="scroll"><table><thead>'+row(head,'th')+'</thead><tbody>'+''.join(row(v) for v in rows)+'</tbody></table></div>'
def section(title,content,open_=False):
    return '<details'+(' open' if open_ else '')+'><summary>'+title+'</summary>'+content+'</details>'
def bars(g,c,label):
    keys=['V3','hybrid','repair','lean','weave','agree','resolve']
    maxv=max(scores[g][k][c]['mean'] for k in keys)
    a='<section><h3>'+label+'</h3>'
    for m in keys:
        z=scores[g][m][c]; val=z['mean']
        colour='ref' if m in ('V3','hybrid') else 'bad' if val>scores[g]['V3'][c]['mean']+1e-10 else ''
        a+='<div class="bar '+colour+'"><span>'+name(m)+'</span><div><i style="width:'+format(val/maxv*100,'.2f')+'%"></i></div><b>'+fmt(val)+'</b></div>'
    return a+'</section>'
cards='<div class="bars">'+bars('dark','trail','Düz koyu duvar')+bars('dark_walk','first6','Dokulu koyu duvar')+bars('light','first6','Ani ışık')+'</div>'
cards+='<p class="small">Düşük değer daha iyi. Her sütunun kendi ölçeği var. Gri çubuklar iki referansı gösteriyor. Turuncu ortalama hata V3’ten yüksek olduğunda kullanıldı. Düz duvarda ilk üç, diğer iki grupta ilk altı kare ölçüldü.</p>'
panels=''
for g,title,cols in [
 ('dark','Düz koyu duvar',['trail','age1','age2','age3','fluct','control','chroma']),
 ('dark_walk','Dokulu koyu duvar',['first','first3','first6','last3','area2','temporal','chroma']),
 ('intact','Kesintisiz hareket',['trail','area','fluct','control','chroma','tail']),
 ('effects','Önceki parlama testi',['near1','near2','trail','area','fluct','chroma']),
 ('light','Yeni ışık dizileri',['first','first3','first6','last3','area2','temporal','chroma']),
 ('walk','Üç zeminde hareket',['first','first3','first6','last3','temporal','quiet','chroma']),
 ('pan','Kesirli kamera hareketi',['temporal','stop','during','band','control','opened']),
 ('spill','Hatalı B okumasının dışarı taşması',['rmse','peak','chroma','area'])]:
    labels=dict(trail='Fark',age1='1. kare',age2='2. kare',age3='3. kare',near1='1. kare',near2='2. kare',first='1. kare',first3='İlk 3',first6='İlk 6',last3='Son 3',fluct='Dalgalanma',temporal='Zamansal',chroma='Renk',tail='4–7',quiet='Uzak',control='Kontrol',area2='Alan %',area='Alan %',stop='Duruş',during='Kayma',band='Kenar',opened='Açılan',rmse='RMS',peak='Tepe')
    def cell(m,c):
        z=scores[g][m][c];v=z['mean']*(100 if c in ('area2','area') and g!='spill' else 1)
        loss=z['above_V3']
        return fmt(v,4)+'<small class="'+('loss' if loss else '')+'">'+(str(loss)+' / '+str(z['count']) if m!='V3' else 'Referans')+'</small>'
    panels+=section(title,table(['Yöntem']+[labels[c] for c in cols],[[name(m)]+[cell(m,c) for c in cols]for m in methods]))
paneltext='<h2>Her adayın kuvvetli ve zayıf olduğu koşullar</h2><p>Bir başlığa dokunarak ölçümleri açabilirsin. Her değerin altında V3’ten kötü olan koşul sayısı ile toplam koşul sayısı var. Tabloyu yatay kaydırabilirsin.</p>'+panels
curve='<h2>Işık değişiminden sonraki altı kare</h2><p>Üçüncü turda aynı pikselleri altı kare boyunca takip ettim. Her satırdaki değerler, o karede farklı geçmişlerden kalan ortalama mutlak farkı gösteriyor.</p>'
for g,title in [('light','Bütün ışık dizileri'),('dark_light','Koyu zeminde ışık'),('fall','Ani kararma'),('rise','Ani aydınlanma'),('flash5','Parlama 5. indekste söndüğünde'),('flash6','Parlama 6. indekste söndüğünde'),('dark_walk','Koyu duvarda nesnenin arkası')]:
    curve+=section(title,table(['Yöntem']+[str(i)+'. kare' for i in range(1,7)],[[name(m)]+[fmt(v,4) for v in row]for m,row in ages[g].items()]),g=='light')
ref='<h2>Sabit görüntü denetimi</h2><p>N3 üç, N1 tek NVIDIA değerlendirmesini gösteriyor. Renk ve kenar hatası sütunları yalnızca koyu pikselleri kapsıyor. Son sütun 32 bölgeden kaçının önceki hibritten daha yüksek N3 hatası verdiğini gösteriyor.</p>'
for s,records in image.items():
    rows=[]
    for m in methods:
        v=records[m];d=v['dark']
        rows.append([name(m),fmt(v['N3']),fmt(v['N1']),fmt(d['rgb']),fmt(d['color']),fmt(v['dark_edge']['rgb']),str(v['above_hybrid'])+' / 32'])
    ref+=section(s.title(),table(['Yöntem','N3','N1','Koyu','Renk','Koyu kenar','Gerileyen'],rows),s=='standard')
proc=section('Derlenmiş shader karşılaştırması',table(['Yöntem','Aritmetik','Okuma','Yazma','Bariyer','Yükleme'],[[name(m)]+[cost[m.lower()]['perf'][k] for k in ('math','image_reads','image_writes','barriers','loads')]for m in methods])+'<p>Shaderc performans ayarıyla derlenmiş SPIR-V içindeki statik sayımlar. İşlem ve bellek sürelerini göstermez.</p>')
text=subprocess.check_output(['pandoc','-f','gfm','-t','html','--wrap=none',str(D/'README.md')],text=True)
header,rest=text.split('<h2',1)
rest='<h2'+rest.replace('<table>', '<div class="scroll"><table>').replace('</table>', '</table></div>')
css="""*{box-sizing:border-box}body{margin:0;background:#eef1f4;color:#192c40;font:16px/1.57 system-ui,sans-serif}main{max-width:1030px;margin:auto;padding:26px}header{border-radius:17px;padding:32px;background:#132f45;color:#fff}header a{color:#9ae8da}header p{max-width:820px}h1,h2{letter-spacing:-.033em;line-height:1.15;text-wrap:balance}h1{font-size:clamp(30px,5vw,50px);margin:.3em 0}h2{margin:38px 0 14px;font-size:27px}h3{font-size:16px;margin:0 0 17px}.tag{font-weight:650;letter-spacing:.13em;color:#9ae8da;font-size:12px}.bars{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-top:16px}section,details{border-radius:14px;background:#fff;padding:18px;min-width:0}details{margin-bottom:8px;padding:12px 16px}summary{cursor:pointer;font-weight:650}details[open] summary{margin-bottom:14px}a{color:#036858}li{margin:.55em 0}p,li{overflow-wrap:anywhere}.bar{display:grid;grid-template-columns:54px 1fr 48px;gap:6px;align-items:center;font-size:14px;padding:4px 0;font-variant-numeric:tabular-nums}.bar div{background:#f0f2f4;border-radius:3px}.bar i{display:block;background:#107666;border-radius:3px;height:11px}.bar.ref i{background:#71849a}.bar.bad i{background:#b56127}.bar b{text-align:right}.small,small{color:#516477;font-size:13px}small{display:block;font-size:11px}.loss{color:#a14b14}.scroll,pre{overflow-x:auto}table{background:white;text-align:right;width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:8px 11px;white-space:nowrap;border-bottom:1px solid #dde4e7}th{background:#dde7ed}td:first-child,th:first-child{position:sticky;left:0;text-align:left;font-weight:650;background:#f6f9fa}tr:hover td{background:#e2f2ee}pre{font-size:13px;padding:16px;background:#123046;color:#eaf5f2;border-radius:12px}code{overflow-wrap:anywhere}footer{margin:40px 0 10px;padding-top:12px;border-top:1px solid #abbec8}@media(max-width:760px){main{padding:12px}header{padding:22px}.bars{grid-template-columns:1fr}h2{font-size:23px}details{padding:12px}table{font-size:13px}}"""
doc='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sade V4 | Koyu yüzey ve ışık</title><style>'+css+'</style></head><body><main><header><div class="tag">LEMMYLEVNI　 /　 ARAŞTIRMA</div>'+header+'</header>'+cards+rest+curve+paneltext+ref+proc+'<footer class="small">Sade V3 korundu. Yazılımsal deneme, 26 Aralık 2026.</footer></main></body></html>'
tree=parser.fromstring(doc)
assert len(tree.xpath('//details'))==19 and len(tree.xpath('//h1'))==1 and not tree.xpath('//script')
for table0 in tree.xpath('//table'):
    counts=[len(j.xpath('th|td')) for j in table0.xpath('.//tr')]
    assert min(counts)==max(counts) and min(counts)>1
assert 'NaN' not in doc
out=dest/'Sade-V4-Karanlik-Isik.html'
out.write_text(doc)
files={}
for pattern in ('*.py','*.md','*.json','*.cpp','*.sh','evidence/*.txt','evidence/*.json','static/*/*.json'):
    for f in D.glob(pattern):files['isik/'+str(f.relative_to(D))]=f
for pat in ['v3.sha256','TEKRAR.md','model_audit.py','lab/make.py','lab/test.cpp','koruma/make.py','koruma/model.py','koruma/follow.cpp','koruma/settled.py','koruma/pins.json','koruma/pan.cpp','koruma/read_ci.py','koruma/read_pan.py','koruma/shadercheck.py','koruma/quiet/quiet.py','koruma/quiet/longtest.py','bkontrol/measure.py','bkontrol/mixmake.py','bkontrol/make.py','bkontrol/inject.cpp','bkontrol/mix.py','bkontrol/anchor.py','bkontrol/band.json','bkontrol/methods.py','bkontrol/endurance.py','bkontrol/evidence/mix-*.txt']:
    for f in D.parent.glob(pat):files[str(f.relative_to(D.parent))]=f
for n,pin in load('../koruma/pins').items():
    assert hashlib.sha256((data/n).read_bytes()).hexdigest()==pin
    files['isik/data/'+n]=data/n
archive=dest/'Sade-V4-Karanlik-Isik-Deneyleri.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
    sums=''
    for k,v in sorted(files.items()):
        z.write(v,k)
        sums+=hashlib.sha256(v.read_bytes()).hexdigest()+'  '+k+'\n'
    z.writestr('SHA256SUMS',sums)
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for line in z.read('SHA256SUMS').decode().splitlines():
        digest,n=line.split('  ')
        assert hashlib.sha256(z.read(n)).hexdigest()==digest
print('verified',len(files)+1,archive.stat().st_size,out.stat().st_size)
