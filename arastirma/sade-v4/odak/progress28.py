"""Offline Turkish scorecard. Render only saved measurements, using one selected program."""
import csv
import io
import json
from pathlib import Path
from summary import D,sha,read

OUT='Sade-V4-Ilerleme-28'
KEYS=('mae','temporal','chroma')
GROUPS=('Duvar ve doku','İki levha','Çift saçak','Parlama ve gölge')
LABELS=('İz hatası','Dalgalanma','Renk hatası')
NAMES=('filament','rivet','tenon','shuttle','spool','loom')
URL='https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.1.19-sade-v4/arastirma/sade-v4/odak'
def num(v,d=0):
    return f'{v:,.{d}f}'.translate(str.maketrans(',.','.,'))
def pct(v,d=2):return '%'+num(v,d)
def drop(a,b):return 100*(1.-b/a)
def stat(rows,n,k):
    power=1 if k=='mae'else 2
    return (sum(x['n']*x['values'][n]['means'][k]**power for x in rows)/sum(x['n'] for x in rows))**(1/power)
def total(rows,n,k):
    return sum(x['values'][n][k] for x in rows)
def steps(rows,n):
    return total(rows,n,'steps')
def check():
    doc=read('review28')
    for k,h in doc['sources'].items():
        if sha(D/k)!=h:raise ValueError(k)
    groups=[list(g['records'].values())for g in doc['groups'].values()]
    rows=sum(groups,[])
    assert list(map(len,groups))==[8,12,16,8] and tuple(doc['ranking'])==NAMES[3:]
    for n,rank in doc['ranking'].items():
        assert rank[1:3]==[steps(rows,n),total(rows,n,'halo')]
    first=min(doc['ranking'],key=doc['ranking'].get)
    assert first==doc['selected']
    return doc,groups,rows,first

def deltas(rows,n,other):
    def fold(kind):return sum(sum(r['changes'][n][other][kind])for r in rows)
    added,gone=fold('added'),fold('gone')
    assert steps(rows,n)-steps(rows,other)==added-gone
    return added,gone

def exported(doc):
    out=io.StringIO()
    w=csv.writer(out,delimiter=';',lineterminator='\r\n')
    w.writerow(['Grup','Ağ','Senaryo','Yöntem','Merkez sayısı','İz MAE','Dalgalanma RMS','Renk RMS','V3 sabitken renk sıçraması','Taşma işareti','En büyük adım hatası (kod²)'])
    for label,g in zip(GROUPS,doc['groups'].values(),strict=True):
        for tag,r in g['records'].items():
            for n in ('V3',*NAMES):
                v=r['values'][n]
                w.writerow([label,*tag.split('/',1),n.capitalize(),r['n'],*[num(v['means'][k],9).replace('.','')for k in KEYS],
                            v['steps'],v['halo'],v['maxima']['pixel']['delta']])
    return out.getvalue()

def table(labels,rows,accent=-1):
    head=''.join(f'<th scope="col">{a}</th>' for a in labels)
    body=''
    for i,row in enumerate(rows):
        assert len(labels)==len(row)
        body+=('<tr class="best">'if i==accent else '<tr>')+f'<th scope="row">{row[0]}</th>'+''.join(f'<td>{v}</td>'for v in row[1:])+'</tr>'
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

def page(i,title,content):
    return f"""<section><header><span><b class="icon">///</b> LEMMYLEVNI &nbsp; / &nbsp; SADE V4</span>
    <span>GÜÇ 3,00 &nbsp; • &nbsp; ARAŞTIRMA 28</span></header>
    <main><div class="eyebrow">{('YAZILIMSAL VULKAN','YEREL KAYIPLAR','SABİT GÖRÜNTÜ VE DONANIM')[i-1]}</div><h1>{title}</h1>{content}</main>
    <footer><a href="{URL}">GitHub araştırma kayıtları</a><span>V3 kullanımda &nbsp; / &nbsp; {i:02d} — 03</span></footer></section>"""

CSS="""
*{box-sizing:border-box}
:root{--ink:#142f37;--dim:#486067;--mint:#00715c;--line:#d5e0dd;--dark:#0d333c;--warn:#963b16}
html{background:#e3ecea;font:15px/1.46 Arial,'Liberation Sans',sans-serif;color:var(--ink);font-variant-numeric:tabular-nums}
body{margin:0}
section{max-width:818px;margin:22px auto;background:white;padding:38px 45px 28px;display:flex;flex-direction:column;break-after:page}
section:last-child{break-after:auto}
header,footer,.eyebrow{font-size:11px;letter-spacing:1.1px;font-weight:700}
header,footer{display:flex;align-items:center;justify-content:space-between;gap:12px}
header{border-bottom:2px solid var(--ink);padding-bottom:12px}
.icon{color:var(--mint);font-size:20px;letter-spacing:-1px;vertical-align:-1px;margin-right:8px}
main{flex:1;padding:22px 0 18px}
.eyebrow{color:var(--mint)}
h1,h2,p{margin:0}
h1{font-size:34px;letter-spacing:-1.1px;line-height:1.12;margin:6px 0 11px;max-width:695px}
h2{font-size:19px;line-height:1.22;letter-spacing:-.3px;margin:21px 0 6px}
p{margin:6px 0 10px}
.intro{font-size:16px;line-height:1.43;color:var(--dim)}
strong{color:var(--ink)}
.kpis{display:grid;grid-template-columns:repeat(3, 1fr);margin:17px 0;background:var(--dark);color:#fff;padding:17px 0}
.kpis div{padding:2px 17px;border-left:1px solid #547178}
.kpis div:first-child{border:none}
.kpis b{display:block;font-size:30px;color:#8fe8c8;line-height:1.15;letter-spacing:-.8px;margin:2px 0}
.kpis small{color:#daeeed;font-size:12px}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:14px;text-align:right;white-space:nowrap}
th,td{padding:7px 9px;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left}
th{font-weight:600}
thead{background:#edf3f2;color:var(--dim);font-size:12px}
.best{color:#006450;background:#def5eb;font-weight:700}
.note,.small{font-size:13px;color:var(--dim);line-height:1.4}
.callout{padding:11px 15px;background:#fff3e7;border-left:4px solid #cf6738;margin-top:14px;color:#643219;font-size:14px}
.callout b{color:var(--warn)}
.bar{display:grid;grid-template-columns:110px 1fr 72px;align-items:center;gap:14px;font-size:14px;margin:10px 0}
.track{height:13px;background:#e8eeed}
.track i{display:block;height:100%;background:#177b6b}
.bar b{text-align:right}
a{color:inherit;text-underline-offset:3px}
footer{padding-top:11px;border-top:1px solid var(--line);color:var(--dim);font-weight:500;letter-spacing:.4px}
@media screen and (max-width:650px){
section{margin:0 auto 12px;padding:23px 16px 19px}header,footer{font-size:10px;letter-spacing:.25px}
h1{font-size:29px}.intro{font-size:15px}header span+span{text-align:right}
.kpis{grid-template-columns:1fr;gap:9px;padding:12px 0}
.kpis div{display:grid;grid-template-columns:1fr 1fr;align-items:center;border:none}.kpis small{grid-column:1}
.kpis b{grid-column:2;grid-row:1/3;text-align:right;font-size:27px}
.bar{grid-template-columns:87px 1fr 56px;gap:7px;font-size:13px}
th,td{padding:7px 6px}table{font-size:13px}footer span{text-align:right}
}
@page{size:A4;margin:0}
@media print{
html,body{background:#fff;margin:0;print-color-adjust:exact;-webkit-print-color-adjust:exact;font-size:14px}
section{width:210mm;min-height:296.5mm;max-width:none;margin:0;padding:9mm 12mm 8mm}
.scroll{overflow:visible}h1{font-size:32px}main{padding:15px 0 11px}
body{line-height:1.36}h2{margin-top:15px}th,td{padding:5px 8px}
.intro{font-size:15px}.kpis{padding:12px 0;margin:13px 0}
.note,.small{line-height:1.32}.callout{padding:9px 13px;margin-top:10px}

}
"""

def render():
    doc,groups,rows,n=check()
    assert n=='shuttle'
    assert [num(stat(rows,n,k),4) for k in KEYS]==['0,1971','0,7796','0,9072']
    total_n=sum(r['n']for r in rows)
    before,after=steps(rows,'tenon'),steps(rows,n)
    new,gone=deltas(rows,n,'tenon')
    assert (before,after,new,gone)==(11440,11303,0,137)
    assert all(r['values'][n]['means'][k]<r['values']['V3']['means'][k]for r in rows for k in KEYS)
    assert all([sum(r['changes'][n]['tenon']['relative'][k]==sign for r in rows) for sign in (-1,0,1)]==[28,16,0] for k in KEYS)
    v3=[stat(rows,'V3',k)for k in KEYS]
    comp=[stat(rows,n,k)for k in KEYS]
    ten=[stat(rows,'tenon',k)for k in KEYS]
    effect=[drop(a,b) for a,b in zip(v3,comp)]
    mins=[min(drop(x['values']['V3']['means'][k],x['values'][n]['means'][k])for x in rows)for k in KEYS]
    cards=''.join(f'<div>{name}<b>{pct(rate)}</b><small>V3’e göre azalma</small></div>'for name,rate in zip(LABELS,effect))
    t=table(['Hata ölçüsü','V3','Tenon','Shuttle','Tenon’a göre'],[
      [label,num(a,4),num(b,4),num(c,4),pct(drop(b,c))+' az']for label,a,b,c in zip(LABELS,v3,ten,comp)])
    methods=table(['Yöntem','Renk sıçraması','Taşma işareti','En kötü adım¹'],
      [[m.capitalize(),num(steps(rows,m)),num(total(rows,m,'halo')),num(max(x['values'][m]['maxima']['pixel']['delta']for x in rows))]for m in NAMES],
      NAMES.index(n))
    first=page(1,'İz azaldı. Renk sıçramaları sürüyor.',f"""
    <p class="intro">Shuttle, 44 geliştirme koşulunun tamamında üç ortalama hatayı da V3’ün altına indirdi. Önceki aday Tenon’a göre ilerleme daha küçük. En yüksek tek piksel hatası aynı kaldı.</p>
    <div class="kpis">{cards}</div>
    <h2>Önceki adıma göre ne değişti?</h2>
    {t}
    <p class="note">İz, hareketli nesnenin arkasında açılan yüzeyin örtücüsüz eşine göre ortalama mutlak RGB hatasıdır. Dalgalanma bu hatanın kareler arası değişimini, renk hatası ise kırmızı ve mavinin yeşile göre sapmasını ölçer. Son iki değer kareli ortalamanın kareköküdür (RMS). Küçük değer daha iyi.</p>
    <p><strong>Tenon’a kıyasla 28 koşulda üç hata da azaldı, 16 koşulda değişmedi.</strong> V3 karşılaştırması iki yazılımsal ağda {num(total_n)} merkez ve her merkezde altı görünür kare üzerinden hesaplandı. Her örnek eşit ağırlıkta. Daha çok merkez içeren koşullar toplamı daha çok etkiler.</p>
    <p>Koşullar tek tek incelendiğinde V3’e göre en küçük azalma izde <strong>{pct(mins[0])}</strong>, dalgalanmada <strong>{pct(mins[1])}</strong> ve renk hatasında <strong>{pct(mins[2])}</strong> oldu.</p>
    <h2>Altı yöntemde aynı 44 koşul</h2>
    {methods}
    <p class="note">¹ Tek pikselde ardışık iki karenin RGB iz farkının kareleri toplamı, kod². Taşma işareti parlak kenar çevresinde hale riski gösterir. Doğrulanmış görsel kusur sayısı değildir.</p>
    <div class="callout"><b>Karar &nbsp; / &nbsp; V3 kullanımda.</b> V3’te renk sabitken Shuttle’da bir kodu aşan {num(after)} renk sıçraması kaldı. Loom daha az taşma işareti verdi. Önceden belirlenen seçim sırasında renk sıçraması önce geldiği için yeni sınava Shuttle seçildi.</div>""")
    detail=table(['Sahne grubu','Koşul','Filament','Tenon','Shuttle','Giderilen²'],
        [[label,len(g),num(steps(g,'filament')),num(steps(g,'tenon')),num(steps(g,n)),num(deltas(g,n,'tenon')[1])]for label,g in zip(GROUPS,groups)]+
        [['Toplam',44,num(steps(rows,'filament')),num(before),num(after),num(gone)]],4)
    def phase(i,k):
        return sum(r['changes'][n]['tenon'][k][i]for r in groups[2])
    ages=[[phase(i,'both')+phase(i,k) for i in range(5)]for k in ('gone','added')]
    assert ages==[[1995,905,22,4,4],[1949,817,22,4,4]]
    ts=table(['Çift saçak','1 → 2','2 → 3','3 → 4','4 → 5','5 → 6'],[[m,*map(num,a)] for m,a in zip(('Tenon','Shuttle'),ages)],1)
    worst=doc['groups']['light']['results'][n]['worst_step']['pixel']
    patch=doc['groups']['plates']['results'][n]['worst_step']['patch']
    frame=doc['groups']['plates']['results'][n]['worst_step']['frame']
    assert (worst['scores']['V3'],worst['delta'],patch['scores']['V3'],patch['delta'])==(33,1522,2065,5605)
    assert frame['tag']==patch['tag']=='alt/inlay/counter' and frame['frame']==patch['frame']==5
    assert (worst['x'],worst['y'],worst['frame'],patch['x'],patch['y'])==(229,146,8,158,99)
    areas=table(['Aynı konum ve an','V3','Shuttle'],[
        ['Gölge · 30 Hz · kare 8 · piksel (229, 146)','33','1.522'],
        ['Çapraz desen · kare 5 · 5×5 alan (158, 99)','2.065','5.605'],
        ['Aynı kare · '+num(frame['count'])+' merkezde toplam',num(frame['scores']['V3']),num(frame['delta'])]])
    plates=[read(label+'_camera')['records']for label in ('shuttle28','rivet27')]
    fixed=[key for key in plates[0]if '/inlay/'in key]
    assert len(fixed)==4 and all(plates[0][k]['sha'][n]==plates[1][k]['sha']['tenon']for k in fixed)
    assert sum(plates[0][k]['regressions'][n]['new']['scene_colour']for k in fixed)==4663
    second=page(2,'137 sıçrama giderildi, 134’ü saçaklarda',f"""
    <p class="intro">Renk sıçramalarının sayısı Filament’e göre <strong>{pct(drop(steps(rows,'filament'),after))}</strong>, Tenon’a göre <strong>{pct(drop(before,after))}</strong> azaldı. En fazla olayın kaldığı iki levha sahnelerinde yalnız bir sıçrama giderildi.</p>
    <h2>Renk sıçramaları nerede azaldı?</h2>
    {detail}
    <p class="note">² Tenon’a göre aynı merkezde, aynı iki kare arasındaki olaylar eşleştirildi. Bu 44 koşulda Shuttle’a özgü yeni bir sıçrama bulunmadı. Sayım, V3’te R−G ve B−G sabitken adayda en az bir farkın bir RGB8 kodundan fazla değiştiği geçişleri kapsar.</p>
    <h2>İlk iki geçişte neler değişti?</h2>
    {ts}
    <p>Çift saçakta nesne çekildikten sonraki ilk geçişte 46, ikincisinde 88 olay giderildi. Son üç geçiş değişmedi. Kalan 2.796 sıçramanın {pct(100*sum(ages[1][:2])/sum(ages[1]))}’i ilk iki geçişte.</p>
    <p>Shuttle, açılan yüzey için eksik ölçümü yakındaki aynı renge sahip bir noktadan kestiriyor. Kestirimi kullanmadan önce eldeki ölçümle üç kanalda da uyuşmasını şart koşuyor.</p>
    <h2>Ortalama iyileşirken kötüleşen yerler</h2>
    {areas}
    <p class="note">Değerler kod² cinsinden zamansal hata toplamları. Tek bir piksel, bir yama ve kare toplamları kendi satırları içinde kıyaslanır. İkinci yazılımsal ağdaki örneklerdir.</p>
    <div class="callout"><b>Öncelik renkli çizgilerin yanındaki koyu zemin.</b> Dört çapraz desen koşulunda Shuttle ve Tenon aynı görüntüleri verdi. 4.663 renk sıçraması kaldı. V3’te renk sabitken iki çizgi komşusu olan koyu zemin geçişlerinin %47,76’sında, iç bölgede ise %3,25’inde sıçrama görüldü. Kamera sabit, iki levha hareketli.</div>""")
    known=read('umber28')['known']['summary']
    saved=read('still27')['test']['stored']
    ref=saved['V3']
    u=known['umber']
    stills=[]
    for m in ('V3','filament','equal','shade','umber','tandem'):
        a=saved[m] if m in saved else known[m]
        lost=a['worse'] if m in saved else a['N3_vs_V3']['worse']
        worse1=a['worse_N1'] if m in saved else a['N1_vs_V3']['worse']
        if m=='filament':assert (lost,worse1)==(195,86)
        if m=='umber':assert (lost,worse1)==(149,101)
        stills.append([m.capitalize(),*[num(a[x],5)for x in ('N3','dark','edge','N1')],str(lost),str(worse1)])
    comp=table(['Yöntem','N3 genel','Koyu N3','Kenar N3','N1 genel','N3 kaybı³','N1 kaybı³'],stills,4)
    costs=read('shuttle28cost')['records']
    v,j=[costs[t]['modes']['perf']['counts'] for t in ('v3',n)]
    assert all(v[t]==j[t]for t in ('image_reads','image_writes','barriers'))
    third=page(3,'Koyu kenarlarda kazanç, N1’de kayıp',f"""
    <p class="intro">Ayrı bir CPU deneyinde Umber, NVIDIA’nın N3 referansına koyu kenarlarda V3’ten daha yaklaştı. N1 referansında hata arttı. <strong>Bu sonuç Shuttle’a ait değil.</strong></p>
    <h2>Tek bir The Witcher 3 sahnesinden 288 bölge</h2>
    {comp}
    <p class="note">N3 ve N1 iki farklı NVIDIA karşılaştırma paneli. Değerler saklama sonrası RGB8 hata RMS’i. ³ İlgili panelde hatası V3’ü aşan bölge sayısı. Filament’in yerleşmiş görüntü hesabı yazılımsal Vulkan’da, dört yeni model CPU’da ölçüldü. V3 sabit karşılaştırma hesabıdır.</p>
    <h2>Umber’ın V3’e göre hata değişimi</h2>
    {''.join(f'<div class="bar"><span>{label}</span><div class="track"><i style="width:{abs(drop(ref[k],u[k]))*20:.3f}%;background:{"#b04b23" if k=="N1" else "#14735f"}"></i></div><b>{"+" if k=="N1" else "−"}{pct(abs(drop(ref[k],u[k])))}</b></div>'for label,k in [('Genel N3','N3'),('Koyu yüzey','dark'),('Koyu kenar','edge'),('Genel N1','N1')])}
    <p class="note">Yeşil azalma, turuncu artış. Tam çubuk %5. Umber’da 149 bölgede N3, 101 bölgede N1 hatası arttı. 25 bölgede iki hedef birden kötüleşti.</p>
    <p>Üç görünümdeki dokuz sabit görüntüden 96 bölge katsayı hesabında kullanıldı. Sonraki 288 bölge daha önce görülmüştü. Bu ölçüm farklı oyunlara veya hareketli sahnelere genellenemez. N3’te en düşük ortalama hatayı Equal verdi. Ancak bu yöntemde koyu kenar hatası V3’e göre arttı.</p>
    <h2>Performans ve karar</h2>
    <p>Shuttle’ın derlenmiş kodunda matematik komutu {num(v['math'])}’ten {num(j['math'])}’e çıktı (<strong>+{pct(-drop(v['math'],j['math']))}</strong>). Görüntü okuma, yazma ve bariyer sayıları sırasıyla {v['image_reads']}, {v['image_writes']} ve {v['barriers']} kaldı. Komut sayımı FPS ölçmez.</p>
    <div class="callout"><b>Eksik doğrulama.</b> RX 9070 XT’de gerçek oyun, ortalama ve düşük yüzdelik FPS, kare süreleri, mikro takılma, giriş gecikmesi ve uzun süreli kararlılık henüz ölçülmedi. Hareketli kamera sınavı bu raporun dışında. 2,00 ve 1,00’a geçilmedi.</div>
    <p class="small">Kaynaklar &nbsp; <a href="{URL}/SHUTTLE28.md">44 koşul</a> &nbsp;·&nbsp; <a href="{URL}/BRAKE28.md">İki levha</a> &nbsp;·&nbsp; <a href="{URL}/UMBER28.md">CPU</a> &nbsp;·&nbsp; <a href="{URL}/STILL27.md">NVIDIA</a> &nbsp;·&nbsp; <a href="{URL}/HARBOR28.md">Sınav planı</a></p>""")
    return '<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sade V4 · 3,00 ilerleme raporu</title><style>'+CSS+'</style><body>'+first+second+third+'</body></html>',exported(doc)

if __name__=='__main__':
    import sys
    if not __debug__:raise RuntimeError('enable assertions')
    root=Path(sys.argv[1])
    content,data=render()
    (root/(OUT+'.html')).write_text(content,encoding='utf-8')
    (root/(OUT+'.csv')).write_text(data,encoding='utf-8-sig')
