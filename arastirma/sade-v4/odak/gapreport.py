"""Compare all 59 methods and retain the isolated light and hair diagnostics."""
import sys
from pathlib import Path
from extended_report import number as f,table
from report import render
from nullreport import details,view,stage,block
from summary import groups,read

NEW=groups['gap'][1].split()


def focus(data):
    extra=read('gap_extra')
    probe=read('gapprobe')
    light=read('gaplight')['report']
    glint=read('glint')
    d=extra['glint']['event/fp16_rgb8']
    long=read('long_gap')
    rows={r['name']:r for r in data}
    controls=['V3','shield','helium','horizon',*NEW]
    def ages(n):
        a=light[n]
        for k in ('age1','age2','age3','first6'):yield f(a[k]['avg'],5)
        yield f(a['first6']['worse'],0)
        yield f(a['first6']['delta'],5)
        yield a['first6']['worst'] if n!='V3' else '—'
    def projection(n):
        for k in ('hueNew','transferHue','emptyNew','transferEmpty'):
            yield f(rows[n][k],0)
        for k in ('blindTrail','blindFluct'):yield f(rows[n][k],5)
    def hair(n):
        j=glint['names'].index(n)
        for region,field in [('all','mae'),('all','temporal'),('glint_hair','mae'),('brake','mae'),('halt','mae'),
                             ('final','mae'),('clear','new_colour')]:
            yield f(d[region][field]['values'][j],0 if field.startswith('new_') else 4)
    def opening(n):
        j=glint['names'].index(n)
        for tag in ('open','lit_open','off'):
            for age in range(3):
                yield f(d[tag+str(age)]['trail']['values'][j],4)
    def perturb(n):
        j=probe['names'].index(n)
        for trust in ('100','50','0'):
            for slot in ('0','1'):
                yield f(probe['ordinary']['results']['P'][trust][slot]['all']['new'][j],0)
        for slot in ('0','1'):yield f(probe['single'][slot]['all']['new'][j],0)
    def boundaries(n):
        labels=read('gaplines')['names']
        for code in ('raw','fp16_rgb8'):
            for suffix in ('','_fixed','_projected','_static'):
                yield f(extra['parts'][code]['hue'][labels.index(n+suffix)],0)
    def duration(n):
        j=long['names'].index(n)
        for k in ('exact/stop','degraded/stop'):
            g=long['groups'][k]
            for label in ('rgb','temporal'):
                yield f(g[label]['mean'][j],4)
                yield f(g[label]['worse'][j],0)
    def numeric(n):
        row=extra['parity'][n]['all']
        yield f(row['max_rgb8'],8)
        for k in ('over_limit','fp16_changed','rgb8_changed'):yield f(row[k],0)
        yield f(rows[n]['math'],0)
    return f"""<section id="katki">
<div class="eyebrow">15. seri · Tek katkı · 3,00</div>
<h2>İlk karede hangi bilgi eksik?</h2>
<p>Yerel Helium tanısında 18 ışık geçişinin ilk karesinde ölçülen 1.386.792 konumun hiçbirinde geçerli geçmiş yoktu. İkinci karede hepsinde vardı. Dört yeni yöntem, eksik bilgi için güncel aşamaya göre ayrı bir renk artışı kestiriyor. Galena ve Umber ayrıca geçmiş düzeltmesini üç kanala eşit dağıtıyor.</p>
{table('Işık sonrası 18 koşul · yazılımsal Vulkan',('İlk','İkinci','Üçüncü','Altı kare','Kayıp / 18','En büyük fark','Koşul'),controls,ages)}
<p class="small">V3’e göre en büyük fark altı kare ortalamasından hesaplandı. Eksi işareti iyileşmeyi gösterir. Olay, aynı yöntemin durağan ışık altındaki çıktısıyla karşılaştırıldı.</p>
<h2>İnce çizgi ve yüzeyin açılması</h2>
<p>İlk dört sütun V3’ün iki renk farkı sabitken bir kodu aşan yeni değişimleri sayar. Son iki sütun çapraz açılma deneyindeki 48 koşulun ortalamasıdır. Bu örneklerde ışık kestirimi devreye girmiyor.</p>
{table('Renk geçişi ve açılma',('Renk 192','Renk 2.304','Boş 192','Boş 2.304','İz','Dalga'),controls,projection)}
<details open><summary>Renk sınırı ve yuvarlama</summary>
<p>İlk dört sütun ham, kalan dört sütun FP16 ardından RGB8 ölçümleri. Asıl hesaba ek olarak sabit rengi koruyarak ortak artışı sınırladık, üç kanalı birlikte sınırladık ve geçmiş düzeltmesini kapattık. Bu ek hesaplar tanı içindir. İki grupta V3’ün sabit kaldığı geçişler farklı olabildiğinden sütunlar birbirinden çıkarılamaz.</p>
{table('192 koşulda renk adımı',('Ham','Sabit renk','Birlikte','Geçmişsiz','RGB8','Sabit renk','Birlikte','Geçmişsiz'),['galena','umber'],boundaries)}
</details>
<h2>Renkli parlama önünde saç telleri</h2>
<p>Modelden önce sabitlenen bu işlemci sınavında 30 × 20 ve 45 × 30 görüntüler, 40 ve 64 kare/sn, iki hareket rehberi, iki başlangıç fazı ve iki vekil kullanıldı. Kameranın durduğu anda karakter hâlâ hareket ediyor. Tam güven varsayımı nedeniyle bu sınav yalnız geçmiş düzeltmesini ayırıyor.</p>
{table('32 saç ve parlama koşulu',('RGB','Zaman','Işıklı saç','Fren','İlk duruş','Son bölüm','Yeni renk'),glint['names'],hair)}
<details open><summary>İlk üç açık kare</summary>
<p>İlk grup art arda üç açık karedeki karakter izini ölçer. İkinci grup ilk açılmada parlama varsa aynı ölçümü yapar. Üçüncü grup ışık söndükten sonra aynı karakterin karanlık eşine kalan uzaklığı ölçer. Değerler 8 bit kod cinsindendir.</p>
{table('Açılma ve sönme',('Açık 1','2','3','Işıklı 1','2','3','Sönme 1','2','3'),glint['names'],opening)}
</details>
<details><summary>İki aşamada tek kodluk değişim</summary>
<p>İlk altı sütunda X ve Q sabitken P bir kod değişiyor. Her güven düzeyinde iki aşama ayrı. Son iki sütunda tek ölçüm değişince eksik katkı bu ölçümün 0,6 katı kabul edildi. Burada Q da değişebilir. V3’ün iki renk farkının da sabit kaldığı payda ilk altı sütunda 162.196, son iki sütunda sırasıyla 5.328 ve 16.730. Bunlar ölçülmüş oyun sıklıkları değildir.</p>
{table('İki aşamada yeni renk',('%100 A','B','%50 A','B','%0 A','B','Dolgu A','Dolgu B'),probe['names'],perturb)}
</details>
<details><summary>43.200 karede duruş ve kötü vektörler</summary>
{table('Duruşlar',('Doğru RGB','Kayıp / 32','Zaman','Kayıp / 32','Bozuk RGB','Kayıp / 32','Zaman','Kayıp / 32'),['V3','shield',*NEW],duration)}
</details>
<details><summary>İşlemci ve yazılımsal Vulkan</summary>
<p>Beş grupta aday başına 5.941.728 kanal karşılaştırıldı. Ana tablonun 1.337.976 kanalı bu toplamın içinde. Aritmetik sütunu statik komut sayısıdır. Donanım süresi ölçülmedi.</p>
{table('Beş grupta sayısal farklar',('Tepe','İhlal','FP16 farkı','RGB8 farkı','Aritmetik'),NEW,numeric)}
</details></section>"""


def build():
    data=read('all')+sum((read(k+'_summary')[2:]for k in ('joint','tonal','flow','band','nullspace','gap')),[])
    assert len(data)==61 and list(read('gap_regressions'))==NEW and all(read('gap_regressions').values())
    body=focus(data)+details()+view(data)+stage(data)+block(data,read('joint_extra'),read('tonal_extra'),read('energy_tonal'))
    page=render(data,read('extended'))
    a=page.index('Son seride Combined')
    b=page.index('Fiziksel ekran',a)
    page=page[:a]+('Umber’da 192 ince çizgi koşulundaki yeni renk adımları Horizon’a göre 536’dan 236’ya indi. '
                    'V3 bu ölçümde sıfır verdi. Dört yeni yöntemde de sabit N1 hatası V3’ün üzerinde. ')+page[b:]
    assert page.count('<section id="toplam"')==1
    return (page.replace('<section id="toplam"',body+'<section id="toplam"')
            .replace('Sade V4 · Odak araştırması','Sade V4 · Tek katkı')
            .replace("let active=candidates.find(r=>r.name==='relief')","let active=candidates.find(r=>r.name==='umber')")
            .replace('Odak araştırması</small>','Tek katkı</small>')
            .replace('<nav>','<nav><a href="#katki">Son deneyler</a>')
            .replace('Son ikisi NumPy ile Vulkan arasındaki','Son ikisi aday başına 1.337.976 kanalda NumPy ile Vulkan arasındaki')
            .replace('yazılımsal Vulkan karesi','yazılımsal Vulkan karesi · CI'))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    Path(sys.argv[1]).write_text(build())
