"""Reproducible research status for 52 identical development cases, not an install package."""
import argparse,csv,io
from pathlib import Path
from summary import D,read,sha
from report31 import STYLE,table,LINK,GROUPS,pct,rate
from progress28 import KEYS,stat,num
from select34 import assess
from matrix26 import require

TITLE='Sade-V4-Durum-33'
SUITES={'pinion31':('pinion',),'heddle32':('heddle','flax','satin'),'pawl33':('pawl','ratchet','axle')}
LABELS=('İz hatası','Dalgalanma','Renk hatası')
HERO=('heddle','axle')

def labels(n):return 'V3' if n=='V3' else n.capitalize()
def change(v):return ('+'if v>0 else '')+num(v)
def gather(full=True):
    docs={}
    key='totals' if full else 'original44'
    groups={}
    summary={}
    for family,names in SUITES.items():
        doc=read(family+('_review' if full else '_44'))
        require(all(sha(D/k)==v for k,v in doc['sources'].items()))
        require(doc['strength']==3. and doc['scope']=='development')
        docs[family]=doc
        require(len(doc['groups'])==4+int(full))
        for title,g in zip(GROUPS,doc['groups'].values()):
            for tag,row in g['records'].items():
                case=groups.setdefault((title,tag),dict(n=row['n'],values={'V3':row['values']['V3']}))
                require(case['n']==row['n'] and case['values']['V3']==row['values']['V3'])
                for n in names:
                    case['values'][n]=row['values'][n]
        if not summary:summary['V3']={**doc[key]['V3'],'peak':None,'math':read(family+'cost')['records']['v3']['modes']['perf']['counts']['math']}
        require(summary['V3']['means']==doc[key]['V3']['means'])
        for n in names:
            if full:assess(doc,n)
            x=doc[key][n]
            peak=max((g['results'][n]['worst_step']['pixel']for g in doc['groups'].values()),key=lambda v:v['delta'])
            math=read(family+'cost')['records'][n]['modes']['perf']['counts']['math']
            summary[n]={**x,'peak':peak,'math':math}
    require(len(groups)==(52 if full else 44))
    samples=list(groups.values())
    for n,x in summary.items():
        require(all(x['means'][k]==stat(samples,n,k)for k in KEYS))
        require(sum(r['values'][n]['steps']for r in samples)==x['steps'])
        require(sum(r['values'][n]['halo']for r in samples)==x['halo'])
    spots=docs['pawl33']['groups']['fringe']['records']
    return docs,groups,summary,spots

def export(groups):
    out=io.StringIO()
    w=csv.writer(out,delimiter=';',lineterminator='\r\n')
    w.writerow(['Grup','Ağ','Koşul','Merkez','Geçiş','Yöntem','İz MAE','Dalga RMS','Renk RMS','Yeni renk adımı','Taşma işareti'])
    for (title,tag),row in groups.items():
        for n,x in row['values'].items():
            w.writerow([title,*tag.split('/',1),row['n'],5*row['n'],labels(n),
                *[str(x['means'][k]).replace('.',',')for k in KEYS],x['steps'],x['halo']])
    return out.getvalue()

def render(docs,groups,summary,spots):
    require(len(groups)==52 and summary['V3']['centres']==613080)
    brake=read('pawl33brake')['totals']['all']['dark_same']
    require(brake['heddle']['n']==46752 and brake['heddle']['energy']==228419 and brake['V3']['energy']==219380)
    require(summary['axle']['halo']==summary['pinion']['halo']+1 and summary['axle']['peak']['delta']==747)
    v=summary['V3']
    def gains(n):
        x=summary[n]
        return [pct(rate(v['means'][k],x['means'][k]),3)for k in KEYS]
    z=docs['pawl33']['against_pinion']['axle']
    h=docs['heddle32']['against_pinion']['heddle']
    scores=[]
    for n,x in list(summary.items())[1:]:
        scores.append([labels(n),*gains(n),num(x['steps']),num(x['halo']),num(x['peak']['delta']),num(len(x['loss']))])
    header=table(['Yöntem','İz ↓','Dalga ↓','Renk ↓','Sıçrama','Taşma','Tepe¹','Kayıp²'],scores)
    parts=[]
    for g in GROUPS:
        fs=[row for (title,_),row in groups.items()if title==g]
        q=[g,num(sum(r['n']for r in fs))]
        for n in ('pinion',*HERO):q.append(num(sum(r['values'][n]['steps']for r in fs)))
        parts.append(q)
    totals=table(['Grup','Merkez','Pinion','Heddle','Axle'],parts)
    same=[]
    for tag,name in [('offset','Kaydırma'),('jitter_offset','Titreşimli kaydırma')]:
        s=spots['alt/cool_near/'+tag]['spot33']
        for point,row in s.items():
            same.append([name,point,*[num(row[n]['step'][0]) for n in ('V3','pinion','pawl','ratchet','axle')]])
    evidence=table(['Koşul','Konum','V3','Pinion','Pawl','Ratchet','Axle'],same)
    changes=[]
    for n,delta in [('heddle',h),('axle',z)]:
        changes.append([labels(n),num(delta['gone']),num(delta['added']),change(delta['added']-delta['gone']),
                        num(delta['lower']),num(delta['higher']),num(delta['changed'][1])])
    contrast=table(['Pinion’a göre','Giden','Yeni','Net','Daha iyi¹','Daha kötü¹','Temiz eş²'],changes)
    require(summary['heddle']['steps']==17188 and summary['pinion']['steps']==17346)
    require(same[0][1]=='200,117' and same[0][2:]==['30','1.445','326','326','6'])
    blocks=''
    for title,k in zip(LABELS,KEYS):
        gain=rate(v['means'][k],summary['heddle']['means'][k])
        blocks+=f'<article><small>{title} azalması</small><b>{pct(gain)}</b><div><i style="width:{gain:.3f}%"></i></div><small>V3 {num(v["means"][k],4)} → Heddle {num(summary["heddle"]["means"][k],4)}</small></article>'
    extras=''
    for g in GROUPS:
        items=[(tag,row)for(title,tag),row in groups.items() if title==g]
        details=[]
        for tag,row in items:
            for n in ['V3','pinion','heddle','axle']:
                x=row['values'][n]
                details.append([tag,labels(n),*[num(x['means'][k],5)for k in KEYS],num(x['steps']),num(x['halo'])])
        extras+=f'<details><summary>{g} · {len(items)} koşul</summary>'+table(['Koşul','Yöntem','İz','Dalga','Renk','Sıçrama','Taşma'],details)+'</details>'
    return f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sade V4 · Test paketine hazırlık · 33. tur</title><style>{STYLE}
header section{{margin-top:24px}}.metric{{font-weight:730;color:#0d6456}}a{{text-underline-offset:3px}}.scroll{{border:1px solid #d8e1e0}}
@media print{{header,article b,article small,header p,header small{{color:#143540;background:white}}main{{padding:0}}.page{{break-before:page}}}}</style></head>
<body><main><header><small>LEMMYLEVNİ &nbsp; / &nbsp; SADE V4 &nbsp; / &nbsp; 33. TUR &nbsp; / &nbsp; GÜÇ 3,00</small>
<h1>Stabil test paketi için tarih henüz belli değil</h1>
<p>V3 kullanımda kalıyor. Heddle 52 geliştirme koşulunda ortalama hataları azalttı. V3’te renk sabitken hâlâ 17.188 sıçrama oluşuyor. Aşağıdaki üç oran aynı Heddle programına ait.</p><section>{blocks}</section></header>
<h2>İki ayrı gelişme</h2><p><b>Heddle</b> renk geçişlerinde 657 sıçramayı önledi, başka yerlerde 499 yeni sıçrama oluşturdu. <b>Axle</b> soğuk saçak sahnesindeki en ağır noktayı 1.445’ten 6’ya indirdi. Ancak Axle’da gölge sahnesinde bir ek taşma işareti oluştu. İki yöntemin sonuçları ayrı ölçüldü.</p>{contrast}
<p class="note">İlk üç sayı aynı adresteki renk sıçramalarını karşılaştırır. ¹ Ardışık kareler arasında hareket hatası daha düşük veya daha yüksek olan geçiş sayısı. ² Örtücüsüz görüntüde değişen RGB örneklerinin sayısı.</p>
<h2>52 koşulda yedi yöntemin karşılaştırması</h2>{header}
<p class="note">Oklar V3’e göre hata azalmasını gösterir. ¹ Tüm sahnelerdeki en yüksek piksel hareket hatası (kod²). Her yöntemin tepe noktası farklı olabilir. ² En az bir ortalama hatası V3’ten yüksek olan koşul sayısı. Sıfır, yerel kayıpları dışlamaz.</p>
<aside><b>Paket kararını ne belirliyor?</b> Yeni sıçramalar ve taşma işaretleri sürüyor. Tek bir adayın gerçek NVIDIA görüntüsüne yakınlığı, ayrıntı ve materyal korunumu, RX 9070 XT’de ortalama ve düşük yüzdelik FPS, kare süreleri, giriş gecikmesi, mikro takılma ve uzun süreli kararlılığı doğrulanmalı. Ardından 2,00 ve 1,00 ayrı değerlendirilecek.</aside>
<h2 class="page">Sorun hangi sahnelerde sürüyor?</h2><p>V3’ün R−G ve B−G değerleri sabitken adayda en az birinin bir kodu geçtiği geçişleri saydık. Bunlar görünür hata oranı veya benzersiz piksel sayısı olarak yorumlanamaz.</p>{totals}
<p><b>Koyu zeminde fren.</b> Girdi tonu değişmeyen 46.752 geçişte hareket hatasının kareleri toplamı V3’te 219.380, Heddle ve Axle’da 228.419 kod². Bu alt grupta hata enerjisi %4,12 daha yüksek. 1.837 sıçrama kaldı. Bu oran, yukarıdaki bütün koşulların kareli ortalama köküyle farklı bir ölçüdür.</p>
<h2>İki pikselde aynı karelerin karşılaştırması</h2><p>İkinci ağ, soğuk saçak, 5 → 6. kare. Birimi kod² olan geçiş hatasında küçük değer daha iyi. Axle’ın ilk noktada gösterdiği kırmızı 1 → 3. Pinion’da 41 → 3. İkinci noktada iki yöntem de V3’ün gerisinde. Axle’ın 52 koşulda en kötü noktası hareketli kamerada (211,152). Hata 747 kod², aynı noktada V3 216.</p>{evidence}
<h2>Ne kadar süre gerekiyor?</h2><p>Bu ortamda 32. turun ön kaydı ile 52 koşullu raporunun kaydı arasında yaklaşık 14 dakika geçti. Aynı anda başka işler de yürüdü. Bu süre yeni bir denemenin ölçeğini gösteriyor. Gerekli deneme sayısı ve fiziksel kartta doğrulama tarihi bilinmiyor.</p>
<p>V3, Heddle ve Axle için optimize edilmiş gölgelendiricide sırasıyla {num(v["math"])}, {num(summary["heddle"]["math"])} ve {num(summary["axle"]["math"])} aritmetik komut sayıldı. Sabit komut sayısı FPS veya giriş gecikmesi ölçmez.</p>
<h2>Koşul başına sonuçlar</h2><p>İki sentetik ağ ve yazılımsal Vulkan. 613.080 merkezde 6 görünür yaş ve 3.065.400 geçiş. Her yöntemin kendi örtücüsüz eşi kullanıldı. İz için mutlak hatanın ortalaması, dalga için ardışık RGB hata farkının, renk için karşıt renk hatasının kareli ortalama kökü alındı. Bağımsız Drift ve Cut sınavları bu tablolara dahil edilmedi.</p>{extras}
<footer>GitHub araştırma kayıtları · <a href="{LINK}/PINION31.md">Pinion</a> · <a href="{LINK}/HEDDLE32.md">Heddle</a> · <a href="{LINK}/PAWL33.md">Axle</a> · <a href="{LINK}/PATCHRISK32.md">Yama incelemesi</a> · <a href="{LINK}/BRAKEPROBE33.md">Fren anı</a></footer></main></body></html>"""

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    a=p.parse_args()
    data=gather()
    for ext,txt in [('html',render(*data)),('csv','\ufeff'+export(data[1]))]:
        f=a.root/(TITLE+'.'+ext)
        if f.exists():require(f.read_bytes()==txt.encode())
        else:
            with f.open('xb')as out:out.write(txt.encode())
        print(f,sha(f))
