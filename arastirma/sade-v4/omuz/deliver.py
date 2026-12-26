"""Render an offline report and a private, reproducible research archive."""
from pathlib import Path
from results import D,load,report
import sys,html,subprocess,hashlib,json,zipfile
from lxml import html as parser
data,texture,dest=map(Path,sys.argv[1:])
stats=report()

import math
image=load('still')
stress=load('colour_stress')
noise=load('noise')
f=load('flicker')
real=load('realtex')
lng=load('continuous')
cost=load('cost')
direct=load('directional')
boundary=load('boundary')
names=list(stats['dark'])
tr=lambda m:dict(V3='V3',v3='V3',second='Ham 2.00',signedfix='SignedFix').get(m,m.capitalize())
def val(x,n=4):return f'{x:.{7 if 0<abs(x)<.0001 else n}f}'.replace('.',',')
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
    return subprocess.run(['pandoc','--from=gfm','--to=html5','--wrap=none'],input=source,text=True,capture_output=True,check=True).stdout.replace('<table','<div class="scroll"><table').replace('</table>','</table></div>')
txt=(D/'README.md').read_text()
header,rest=txt.split('\n## ',1)
doc=split(header)
body=split('## '+rest)
panel='<h2>Ayrıntılı sonuçlar</h2><p>Vulkan tablolarında üst satır ortalamayı, alt satır hatanın V3’ü geçtiği koşul sayısını verir. Örneğin 1/4, dört koşuldan birinde gerileme olduğunu gösterir. Kırmızı sayı gözle fark edilebilirlik eşiği belirtmez. Tablolar yatay kaydırılabilir.</p>'

import records as rr
from statistics import mean
part=rr.breakdown()
names=list(stats['dark'])
rates=(30,45,60,90)
def parts(m,freq=rates):
    return [v for (net,hz,c),v in part.items()if c==m and hz in freq]
def metric(m,k,freq=rates):return mean(v[k] for v in parts(m,freq))
def share(m):
    total=stats['dark'][m]['fluct']['avg']
    return 100*metric(m,'edge_part')/total
panel+='<h2>Nesne kenarı ve duvarın içi</h2><p>Her koşulda değişimin mutlak toplamını iki konuma ayırdım. İç ve kenar katkılarının toplamı eski dalgalanma ölçüsünü verir. Kenar payı, ortalama kenar katkısının ortalama toplam değişime oranıdır. Son iki sütunun paydası ilgili bölgenin kendi kanal sayısıdır.</p>'
panel+=detail('Sekiz koşulun ortalaması',tab(['Yöntem','Toplam','İç katkı','Kenar katkısı','Kenar payı','İç ort.','Kenar ort.'],[[tr(m),val(stats['dark'][m]['fluct']['avg']),val(metric(m,'inner_part')),val(metric(m,'edge_part')),val(share(m),1)+'%',val(metric(m,'inner')),val(metric(m,'edge'))]for m in names]),True)
for hz in rates:
    panel+=detail(str(hz)+' Hz · iki vekil ortalaması',tab(['Yöntem','Kenar örnek oranı','İç katkı','Kenar katkısı','Kenar önce','Kenar sonra'],[[tr(m),val(100*metric(m,'edge_weight',[hz]),2)+'%']+[val(metric(m,k,[hz])) for k in ('inner_part','edge_part','edge_prev','edge_now')] for m in names]))
panel+=grid('Düz koyu duvar · 8 koşul',[('dark','trail','İz'),('dark','fluct','Dalgalanma'),('dark','control','Kontrol'),('dark','chroma','Renk'),('dark','area','Alan oranı')],True)
groups=[('flat_walk','Düz koyu'),('dark_walk','Dokulu koyu'),('tint_walk','Renk farkı kademeli'),('mid_walk','Orta ton'),('colour_walk','Renkli'),('light','Tüm ışık dönüşleri'),('dark_rise','Koyudan aydınlığa'),('rise','Aydınlanma'),('fall','Kararma'),('flash5','Parlama 5'),('flash6','Parlama 6')]
for g,t in groups:
    panel+=grid(t+' · eşlenmiş 6 kare',[(g,c,l) for c,l in [('first','İlk kare'),('first6','Ortalama'),('temporal','Değişim RMS'),('away','Büyüme'),('reborn','Geri dönen oran'),('reborn2','Tekrar >2 oranı'),('chroma','Renk RMS'),('area2','Alan oranı')]])
panel+=grid('Hata eklenmiş B ve kesirli hareket',[('inside','rmse','Hatalı merkez'),('spill','rmse','Dış şerit'),('outside','rmse','Uzak alan'),('pan','temporal','Kayma'),('pan','stop','Duruş')])
panel+=grid('İlk ışık testi ve hiç örtülmeyen duvar',[('effects','near1','Işık 1'),('effects','near2','Işık 2'),('intact','trail','Duvar'),('intact','fluct','Değişim'),('intact','control','Kontrol')])
panel+='<h2>İzin zamana göre değişimi</h2><p>Aynı piksellerin ortalama mutlak hatası. Ortalama azalsa bile bazı piksellerde iz geri dönebilir.</p>'
panel+=''.join(ages(k,n) for k,n in groups)

panel+='<h2>Işık değişiminden sonra</h2><p>Kararma ve aynı sonucu üreten ikinci parlama bir kez sayıldığında 18 ölçüm kalır. Alt bölüm 24 ölçümün tamamını içerir.</p>'
for sample,label in [('light18','18 ölçüm'),('light','24 kayıt')]:
    panel+=grid(label+' · ışık dönüşü', [(sample,k,v) for k,v in [('age1','1. kare'),('age2','2. kare'),('first6','Altı kare'),('temporal','Değişim RMS'),('away','Büyüme')]])
panel+=grid('Parlama 5 · üçüncü kare', [('flash5',k,v) for k,v in [('age1','1. kare'),('age2','2. kare'),('age3','3. kare'),('age4','4. kare')]])
panel+='<h2>Sabit karede ayrıntı</h2><p>Üç stilin her birinde aynı kareden dört ayrı grup, her grupta 32 bölge ölçüldü. Yatay sütunu bitişik iki koyu pikselin yatay farkındaki hatayı ölçer. Uç değerler, V3’te açık aralıkta kalıp adayda 0 veya 255’e giden RGB8 kanallarının sayısıdır.</p>'
tiles=[t for z in image.values() for t in z.values()]
panel+=detail('N3 hatası ve V3’ü aşan hata sayısı · 12 grup',tab(['Yöntem','N3 RMS','N3','Koyu N3','Koyu renk','Kenar','Yatay','N1','Kötü bölge / 384','Yeni uç değer'],[[tr(m),val(math.sqrt(sum(v[m]['N3']**2 for v in tiles)/len(tiles)))]+[sum(v[m][k]>v['V3'][k]+1e-10 for v in tiles) for k in ('N3','dark','color','edge','horizontal','N1')]+[sum(v[m][k] for v in tiles) for k in ('worse','clip8')] for m in names]),True)
for style,sets in image.items():
    for grp,im in sets.items():
        panel+=detail(style.title()+' · grup '+grp+' · 32 bölge',tab(['Yöntem','N3','Koyu N3','Koyu renk','Kenar','Yatay','N1','Kötü bölge'],[[tr(m)]+[val(v[k],5) for k in ('N3','dark','color','edge','horizontal','N1')]+[v['worse']] for m,v in im.items()]))


panel+='<h2>Gri yüzeyler</h2><p>Merkez ve merkezdeki iki katkı gri. Her sütundaki 41.472 düzenden kaçında 8 bit yuvarlama sonrası kanalların ayrıştığı sayıldı. Bu test hareket içermez.</p>'
panel+=detail('Gri pikselde kanal ayrışması',tab(['Yöntem','Eşit kontrol','Giriş','İlk katkı','İkisi birlikte'],[[tr(m)]+[boundary[k][m]['tint']for k in ('uniform','X','A','both')] for m in names[1:]]))
panel+='<h2>Eski renge ve ters yöne kayma</h2><p>İki geçmişin farkı eski nesnenin renk yönüne izdüşürülür. Zıt işaretler birbirini yok etmeden ayrı ayrı ortalanır. V3’ten kötü sonuçlar 56 eşleşmeden sayılır. Tek kod denemeleri ayrı çalışır. Aynı kanal veya yakın komşuya etkileri gösterilir.</p>'
pairs=[z for g in direct['cases'].values() for z in g.values()]
for typ,how in [('raw','Kesirli'),('rounded','RGB8')]:
    def col(i,key):
        n=sum(v[typ][key][i]>v[typ][key][0]+1.e-10 for v in pairs)
        return val(direct['mean'][typ][key][i])+f'<small>{n}/56 gerileme</small>'
    panel+=detail(how+' · 56 eşleşme',tab(['Yöntem','Eski renk','Ters yön','Eski büyüme','Ters büyüme','Renk RMS','Tüm RMS'],[[tr(m)]+[col(i,key)for key in ('old','overshoot','old_growth','overshoot_growth','color','rms')] for i,m in enumerate(names)]))
    for key,label in [('old','Eski renk'),('overshoot','Ters yön')]:
        panel+=matrix(how+' · '+label,names,[(k,v[typ][key])for k,v in direct['by_color'].items()])
for k,t in [('source','Anlık giriş'),('other','Eski katkı')]:
    z=direct['impulses'][k]['rounded']
    panel+=detail(t+' · 416 tek kod dürtüsü',tab(['Yöntem','İlk tepki','En çok','1 üstü','Komşu tepe','Sonraki RMS'],[[tr(m),val(z['immediate'][i]),z['max'][i],z['over1'][i],z['near_max'][i],val(z['tail']['rms'][i])]for i,m in enumerate(names)]))

extra=load('extra')
spectrum=load('spectrum')
seq=load('transitions')
def contrast(label,z,keys,mode='raw'):
    def measure(i,k):
        v=z['mean'][mode][k][i]
        bad=z['worse'][mode][k][i]
        return val(v,5)+f'<small>{bad}/{z["n"]} gerileme</small>'
    return detail(label,tab(['Yöntem']+[n for k,n in keys],[[tr(m)]+[measure(i,k) for k,n in keys]for i,m in enumerate(names)]))
fields=[('old','Eski yön'),('overshoot','Ters yön'),('rms','RMS'),('color','Renk RMS'),('away','Büyüme')]
panel+=contrast('Önceki 96 ek koşul',dict(n=96,mean=extra['mean'],worse=dict(raw=extra['worse'])),fields)
panel+='<h2>160 renk çifti</h2><p>Her renkte R + 2G + B farkı sabit tutuldu. Kanal başına eklenen parlaklık 0, 28 veya 84 kod. İki vekil dönüşümün çıkışı yarı hassasiyete yuvarlanır. Diğer hesaplar CPU modelindedir.</p>'
for typ,label in [('raw','Kesirli'),('rounded','RGB8')]:
    panel+=contrast(label+' · bütün renkler',spectrum,fields,typ)
    for k,t in [('hue0','Sabit parlaklık'),('hue28','Orta değişim'),('hue84','Güçlü değişim'),('grey','Gri kontrol')]:
        panel+=contrast(label+' · '+t,spectrum['groups'][k],fields,typ)
panel+='<h2>Renk şeritli duvar</h2><p>Parlaklık ağırlıkları ile nesne hareketi ilk duvarla aynı tutuldu. Bu deneye altı gruptaki 24 yöntem ve V3 girdi.</p>'
hue=stats['hue']
panel+=detail('Koyu duvar · sekiz koşul',tab(['Yöntem','İz','İz alanı','Dalgalanma','Renk','Kontrol','Tepe'],[[tr(m)]+[cell(v[k]) for k in ('trail','area','fluct','chroma','control','peak')]for m,v in hue.items()]))
panel+='<h2>Büyüme, sönme ve işaret değişimi</h2><p>İlk üç sütun önceki dalgalanmayı eksiksiz böler. Son dört sütun büyüme ve sönmenin konuma göre dağılımını gösterir. Tüm katkılar aynı toplam kanal sayısına bölünür.</p>'
movement=load('moves')
for field,head in [('dark','Düz duvar'),('hue','Renkli duvar')]:
    panel+=detail(head+' · 8 koşul',tab(['Yöntem','Büyüme','Sönme','İşaret','İç artış','Kenar artışı','İç sönme','Kenar sönmesi'],[[tr(m)]+[val(values[k]['avg'],5)+f'<small>{values[k]["worse"]}/8 artış</small>'for k in ('growth','decay','flip','inner_growth','edge_growth','inner_decay','edge_decay')]for m,values in movement[field].items()]),True)
panel+='<h2>Hareketli çizginin komşu yüzeye etkisi</h2><p>Normal akışta ilk iki geçiş serbest. Yalıtılmış akışta çizgi dışındaki girdiler, geçmiş ve ilk iki katkı sabit tutuldu. Yeni adım sayısı, V3’ün sabit kaldığı ve adayın bir kodu geçtiği konumları sayar.</p>'
for src,title0 in [('filament','Dikey geçiş'),('transverse','Yatay geçiş'),('taps_wire','Tek tek komşular · dikey'),('taps_transverse','Tek tek komşular · yatay')]:
    rec=load(src)
    for label,z0 in rec['groups'].items():
        for measure,heading in [('hue','Eş parlaklıktaki iki renk'),('empty','Çizgisiz kontrol')]:
            series=z0['fp16_rgb8'][measure]
            panel+=detail(title0+' · '+label+' · '+heading,tab(['Yöntem','Renk RMS','Adım','Tepe','Kalan','Bir kod üstü','Yeni adım'],[[tr(m)]+[val(series[k][i]) if k not in ('over1','new_over1') else str(series[k][i])for k in ('colour','step','peak_step','tail','over1','new_over1')]for i,m in enumerate(rec['names'])]))
for src,title0 in [('transverse','Yatay geçiş'),('taps_transverse','Tek tek komşular')]:
    rec=load(src)
    for pair,groups0 in rec['by_pair'].items():
        series=[(k,v['fp16_rgb8']['hue']['step'])for k,v in groups0.items()]
        panel+=matrix(title0+' · ortak parlaklık '+val(rec['luma'][pair],3),rec['names'],series)
panel+='<h2>Komşuları tek tek değerlendiren CPU deneyleri</h2><p>Bu deneyler bağımsız shader ölçümlerine dahil edilmedi. Önceki Glide skorları iki uygulamada aynı olmalıdır.</p>'
te=load('taps_exposure')
tc=load('taps_transitions')
panel+=matrix('Pozlama ve açılma',te['names'],[(k,te['mean']['raw'][k])for k in ('rms','color','step','away','edge','interior')])
panel+=matrix('Kamera hareketi ve ışık',tc['names'],[(k,tc['mean']['raw']['pair'][k])for k in ('rms','color','step','away','old','overshoot')])
panel+='<h2>Yüzey açılırken pozlama değiştiğinde</h2><p>Altı karedeki fark, aynı noktayı hiç örtülmemiş eşine göre ölçer. Kenar ve iç kısım, ilk açık karedeki konuma göre ayrıldı. Alt satırdaki sayılar gerileme görülen alt koşulları sayar.</p>'
expo=load('exposure')
for typ,how in [('raw','Kesirli'),('rounded','RGB8')]:
    more=[('rms','İz RMS'),('color','Renk RMS'),('step','Adım'),('away','Büyüme'),('edge','Kenar'),('interior','İç kısım'),('target','Hedef hatası')]
    panel+=contrast(how+' · 96 alt koşul',expo,more,typ)
    for k,distribution in expo['by_light'].items():panel+=contrast(how+' · '+k,distribution,more,typ)
    for k,distribution in expo['by_surface'].items():panel+=contrast(how+' · '+k,distribution,more,typ)
phase=load('phase')
panel+=detail('Sabit duvar · değişen RGB8 kanalı / 12.144',tab(['Yöntem']+list(phase),[[tr(m)]+[data[m]['changed'] for data in phase.values()] for m in phase['wide']]))
panel+='<h2>Kamera yön değiştirdiğinde</h2><p>Altı ortak karede kalan geçmiş etkisi ile olayın başlangıcından itibaren üç geçişli CPU hedefine uzaklık farklı büyüklüklerdir. Hareketli hedef de vekil işlevlerle hesaplanmıştır. 36 çiftte üç olay ve üç kamera yolu yer alır.</p>'
for group,title in [('pair','Kalan iz'),('target','Üç geçişli hedef')]:
    for typ,how in [('raw','Kesirli'),('rounded','RGB8')]:
        data0=seq['mean'][typ][group]
        panel+=matrix(title+' · '+how,names,[(label,data0[k]) for k,label in [('rms','RMS'),('step','Değişim'),('away','Artış'),('back','Geri dönüş'),('color_step','Renk değişimi'),('luma_step','Parlaklık değişimi')]])
    for key,title2 in [('by_event','Olay'),('by_camera','Kamera')]:
        panel+=matrix(title+' · '+title2,names,[(k+' / '+v,t['raw'][group][v]) for k,t in seq[key].items()for v in ('rms','step')])
panel+='<h2>Diğer CPU denemeleri</h2><p>İki vekil işlev ve iki geçiş sırası kullanıldı. Bunlar duvar onarımını tam modellemez. Büyüme, sıfırdan uzaklaşan hata miktarıdır. Değişim RMS ve toplam hata ile birlikte değerlendirilir.</p>'
for title,d,keys in [('Yapay yüzeyler',f,['small','sat','pan38','brake','sweep','flashA','moving']),('Çapraz hareket ve renk',stress,['sat_dark','sat_mid','sat_bright','hue_dark','pan_xy','mix_xy','flash_xy']),('Beş kaynak görüntüsü',real,['pan38','brake','flashA','moving'])]:
    for met,nam in [('away','Artış'),('rounded_away','RGB8 artış'),('level','Hata RMS'),('step','Geçiş RMS')]:
        panel+=matrix(title+' · '+nam,d['names'],[(k,(next(iter(d['mean'][k].values())) if d is not real else d['mean'][k])[met]) for k in keys])
for met,label in [('out_step','Çıkış değişimi'),('gradient','Yatay fark hatası'),('away','Artış'),('level','Hata RMS')]:
    panel+=matrix('Gürültü · '+label,noise['names'],[(k,noise['mean'][k][met]) for k in ['mono','rgb','sparse','faint','line','sat8','pan8','line8','steps','dither']])
panel+=matrix('16.384 adım · RMS',lng['methods'],[(k,lng['mean'][k]) for k in ['moving','brake','flash','B_affected','B_halo','A_affected','A_halo']])
panel+=detail('SPIR-V · süre ölçümü yok',tab(['Yöntem','Okuma','Yazma','Bariyer','Matematik','Dal','Toplam'],[[tr(m)]+[r['perf'][k] for k in ('image_reads','image_writes','barriers','math','branches','total')] for m,r in cost.items()]))
css="""*{box-sizing:border-box}body{margin:0;font:16px/1.58 system-ui,sans-serif;background:#f1f4f6;color:#183146}main{max-width:1010px;margin:auto;padding:24px}header{color:#fff;background:#123149;padding:28px;border-radius:15px}h1,h2{line-height:1.17;letter-spacing:-.025em}h1{font-size:clamp(28px,5vw,45px);margin:.36em 0}h2{font-size:25px;margin:1.5em 0 .5em}a{color:#006753}header a{color:#afe9d8}header p:last-child{margin-bottom:0}summary:focus-visible{outline:3px solid #007963}h3{line-height:1.24}strong{font-weight:700}#icindekiler{margin-top:1.2em}.tag{font-size:12px;letter-spacing:.12em;font-weight:650;color:#afe9d8}p,li{overflow-wrap:anywhere}header p{max-width:860px}li{margin-bottom:.5em}.scroll,pre{overflow-x:auto}details{margin:8px 0;background:white;border-radius:11px;padding:.83em 1em}summary{font-weight:670;cursor:pointer}details[open] summary{margin-bottom:12px}table{font-size:14px;font-variant-numeric:tabular-nums;background:white;text-align:right;border-collapse:collapse;width:100%}td,th{padding:8px 10px;white-space:nowrap;border-bottom:1px solid #dfe4e8}th{background:#dae5ec}td:first-child,th:first-child{position:sticky;left:0;text-align:left;font-weight:650;background:#f6f9fa}tr:hover td{background:#e3f1ee}small{font-size:11px;display:block}.ok{color:#006751}.bad{color:#a43e10}footer{margin-top:2em;font-size:13px;color:#486074}svg{display:block;max-width:100%;height:auto;width:100%}.plot{padding:12px;border-radius:12px;background:white}.plot h3{margin:.3em 0 0;font-size:17px}.plot p{margin:0 0 8px;color:#4b6273;font-size:13px}@media(max-width:700px){main{padding:12px}header{padding:19px}table{font-size:13px}details{padding:11px}}"""
def plot(group='dark_walk'):
    keys=['V3','shoulder','glide','relative' if group=='dark_walk' else 'bonly']
    palette=['#425368','#966324','#1c60ad','#007963']
    pts=[[stats[group][m]['age'+str(i)]['avg'] for i in range(1,7)]for m in keys]
    limit=max(max(v) for v in pts)*1.06
    h='<div class="plot"><h3>Dokulu koyu duvar</h3><p>Cisim çekildikten sonra aynı piksellerdeki ortalama mutlak fark</p><svg viewBox="0 0 550 235" role="img" aria-label="Altı kare boyunca hata"><g font-family="system-ui" font-size="12" fill="#46596c">'
    if group=='flash5':
        h=h.replace('Dokulu koyu duvar','Parlama 5 · üçüncü kareye uzayan iz').replace('Cisim çekildikten sonra aynı piksellerdeki ortalama mutlak fark','Aynı girdiye geçtikten sonra eski ışık geçmişinin etkisi')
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
def partition_chart(group='dark'):
    region=part if group=='dark' else rr.hue()[1]
    title=('Düz' if group=='dark' else 'Renk şeritli')+' koyu duvarda dalgalanma'
    methods=['V3','shoulder','glide','broad','woven','relative']
    width=max(stats[group][m]['fluct']['avg'] for m in methods)
    box=['<div class="plot"><h3>'+title+'</h3><p>Çubuklar iki bölgenin toplam değişime katkısını gösteriyor. Kısa çubuk daha az değişim demek.</p><svg role="img" aria-label="Koyu duvarda iç bölge ile nesne kenarının mutlak değişime katkısı" viewBox="0 0 560 232"><g font-family="system-ui" font-size="15" fill="#1a3948">']
    for x,c,name0 in [(108,'#12665d','Duvarın içi'),(295,'#bd661e','Nesne kenarı')]:
        box.append(f'<rect x="{x}" y="9" width="14" height="14" rx="2" fill="{c}"/><text x="{x+20}" y="22">{name0}</text>')
    for j,m in enumerate(methods):
        a,b=[mean(v[k] for tag,v in region.items() if tag[-1]==m) for k in ('inner_part','edge_part')]
        y=38+j*32
        assert abs(a+b-stats[group][m]['fluct']['avg'])<1.e-10
        box.append(f'<text x="4" y="{y+14}">{tr(m)}</text><rect x="108" y="{y}" width="{360*a/width:.4f}" height="17" fill="#12665d"/><rect x="{108+360*a/width:.4f}" y="{y}" width="{360*b/width:.4f}" height="17" fill="#bd661e"/><text x="550" y="{y+14}" text-anchor="end">{val(a+b)}</text>')
    return ''.join(box)+'</g></svg></div>'
body=body.replace('</table></div>','</table></div><br>'+partition_chart('hue'),1)
assert body.count('Düz ve dokulu yüzeyler</h2>')==1
body=body.replace('Düz ve dokulu yüzeyler</h2>','Düz ve dokulu yüzeyler</h2>'+partition_chart())
panel=panel.replace('<h2>İzin zamana göre değişimi</h2>','<h2>İzin zamana göre değişimi</h2>'+plot())
panel=panel.replace('<h2>Işık değişiminden sonra</h2>','<h2>Işık değişiminden sonra</h2>'+plot('flash5'))
page='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Sade V4 · Shoulder ve titreme araştırması</title><style>'+css+'</style></head><body><main><header><div class="tag">LEMMYLEVNI　 /　 SADE V4　 /　 3.00</div>'+doc+'</header>'+body+panel+'<footer>27 Aralık 2026　·　Yazılımsal sınama　·　V3 korundu</footer></main></body></html>'
tree=parser.fromstring(page)
assert len(tree.xpath('//svg'))==4
assert len(tree.xpath('//h1'))==1 and not tree.xpath('//script') and len(tree.xpath('//details'))>=30
assert len(tree.xpath('//polyline'))==8 and len(tree.xpath('//circle'))==48
assert len(tree.xpath('//details'))>=90
assert not tree.xpath('//img|//iframe|//script|//link|//object')

# Recheck every decision table from raw records.
from summary import tables
short=tree.xpath('//table')[:len(tables)]
for table,rows in zip(short,tables,strict=True):
    values=[[item.text_content().strip() for item in tr.xpath('./td|./th')] for tr in table.xpath('.//tr')]
    assert values==rows,(values[:1],rows[:1])
for t in tree.xpath('//table'):
    a=[len(r.xpath('./td|./th')) for r in t.xpath('.//tr')]
    assert min(a)==max(a) and len(a)>1
assert 'NaN' not in page and 'TODO' not in page
out=dest/'Sade-V4-Shoulder.html'
out.write_text(page)
files={'Sade-V4-Shoulder.html':out}
for ext in ('*.py','*.md','*.sh','*.inc','*.cpp','evidence/*.txt','evidence/*.json','static/*/*.json'):
    for v in D.glob(ext):files['omuz/'+str(v.relative_to(D))]=v
for pattern in ['yuvarlak/records.py', 'yuvarlak/make.py', 'yuvarlak/second.py', 'yuvarlak/third.py', 'yuvarlak/fourth.py', 'yuvarlak/fifth.py', 'yuvarlak/hue.py', 'yuvarlak/evidence/fifth-*.txt', 'yuvarlak/evidence/component.json', 'yuvarlak/evidence/channel_exposure.json', 'yuvarlak/evidence/channel_transitions.json', 'yuvarlak/evidence/directional.json', 'yuvarlak/evidence/flicker.json', 'yuvarlak/evidence/still.json', 'yuvarlak/evidence/continuous.json', 'yuvarlak/evidence/colour_stress.json', 'yuvarlak/evidence/realtex.json', 'yuvarlak/evidence/noise.json', 'yuvarlak/evidence/cost.json']+['ayrim/records.py', 'ayrim/evidence/fourth-*.txt', 'ayrim/make.py', 'ayrim/second.py', 'ayrim/third.py', 'ayrim/fourth.py', 'ayrim/evidence/still.json', 'ayrim/evidence/continuous.json', 'ayrim/evidence/realtex.json', 'ayrim/evidence/noise.json', 'ayrim/evidence/colour_stress.json', 'ayrim/evidence/flicker.json', 'ayrim/evidence/cost.json', 'ayrim/evidence/directional.json']+['bagimsiz/evidence/second-*.txt','bagimsiz/records.py','bagimsiz/directional.py','bagimsiz/DIRECTIONAL.md','bagimsiz/independent.py','bagimsiz/make.py','bagimsiz/second.py','bagimsiz/third.py','bagimsiz/fourth.py','bagimsiz/evidence/still.json','bagimsiz/evidence/flicker.json','bagimsiz/evidence/realtex.json','bagimsiz/evidence/continuous.json','bagimsiz/evidence/noise.json','bagimsiz/evidence/colour_stress.json','bagimsiz/evidence/cost.json','bagimsiz/evidence/directional.json','denge/*.py','denge/*.inc','denge/REVERSAL.md','denge/FLICKER.md','denge/evidence/center-*.txt','denge/evidence/colour.json','denge/evidence/cost.json','denge/evidence/realtex.json','denge/evidence/flicker.json','v3.sha256','lab/make.py','lab/test.cpp','koruma/make.py','koruma/model.py','koruma/follow.cpp','koruma/settled.py','koruma/pins.json','koruma/pan.cpp','koruma/read_ci.py','koruma/read_pan.py','koruma/shadercheck.py','koruma/quiet/quiet.py','koruma/quiet/longtest.py','bkontrol/measure.py','bkontrol/mixmake.py','bkontrol/make.py','bkontrol/inject.cpp','bkontrol/mix.py','bkontrol/anchor.py','bkontrol/band.json','bkontrol/methods.py','bkontrol/endurance.py','bkontrol/evidence/mix-*.txt','isik/*.py','isik/after.cpp','isik/advance-long.json','isik/finalgrid.json','isik/picture.json','isik/evidence/texture-*.txt','isik/evidence/late-*.txt']:
    for v in D.parent.glob(pattern):
        if v.name!='deliver.py':files[str(v.relative_to(D.parent))]=v
files['TEKRAR.md']=D/'HOW.md'
for name,sha in json.loads((D.parent/'koruma/pins.json').read_text()).items():
    assert hashlib.sha256((data/name).read_bytes()).hexdigest()==sha
    files['omuz/data/'+name]=data/name
for name in ['LICENSE','sources.json']+[v['path'] for v in real['inputs']]:files['omuz/textures/'+name]=texture/name
archive=dest/'Sade-V4-Shoulder-Deneyleri.zip'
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
