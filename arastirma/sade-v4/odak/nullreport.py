"""Fourteen-series offline comparison and focused P/Q perturbation experiments."""
import sys
from pathlib import Path
from summary import groups,read
from extended_report import number as f,table
from report import render
from flowreport import stage
from jointreport import block
from bandreport import view

NEW=groups['nullspace'][1].split()


def details():
    extra=read('nullspace_extra')
    v=read('nullveil')
    probe=read('nullprobe')
    energy=read('energy_nullspace')['test']['all']['methods']
    long=read('long_nullspace')
    steps=read('sensitivity_end')['summary']['methods']
    projection=read('projectiontest')['summary']
    light=read('nulllight')['methods']
    def gap(n):
        for count in extra['gap']['hue'][n]:
            yield f(count,0)
    def ages(n):
        sample=light[n]['rows']['alt/mid/flash5']
        for age in range(1,7):yield f(sample['age'+str(age)],4)
        yield f(sample['first6'],4)
        yield f(sample['peak'],0)
    def lighting(n):
        for surf in ('dark','mid','colour'):
            entry=light[n]['surface'][surf]
            yield f(entry['avg'],4)
            yield f(entry['worse'],0)
    def changed(n):
        i=probe['names'].index(n)
        for k in ('P','Q','opposite'):
            r=probe['results'][k]['trust1_slot0']['all']
            yield f(r['new'][i],0)
            yield f(r['rounded_peak'][i],0)
    def colour(n):
        for tag in ('hue','empty'):
            for suffix in ('','_no_history'):
                yield f(extra['parts'][tag][n+suffix],0)
    def pairs(n):
        i=v['names'].index(n)
        for k in ('on','off'):
            vals=extra['veil'][k]['fp16_rgb8']
            for region in ('open0','open1'):
                yield f(vals[region]['trail']['values'][i],4)
            yield f(vals['open1']['growth']['values'][i],4)
            yield f(vals['clear']['new_colour']['values'][i],0)
    def still(n):
        r=energy[n]
        for k in ('N3','N1','X','Q'):yield f(r[k],5)
        for k in ('X','Q'):yield f(r['paired'][k]['lower'],0)
        yield f(r['N3_worse'],0)
    def motion(n):
        i=long['names'].index(n)
        for k in ('exact','degraded'):
            g=long['groups'][k+'/stop']
            yield f(g['rgb']['mean'][i],4)
            yield f(g['rgb']['worse'][i],0)
            yield f(g['temporal']['mean'][i],4)
            yield f(g['temporal']['worse'][i],0)
    def precision(n):
        h=extra['parity'][n]['all']
        yield f(h['max_rgb8'],8)
        for k in ('over_limit','fp16_changed','rgb8_changed'):yield f(h[k],0)
    def clip(n):
        x=steps['mixed/'+str(20+4*NEW.index(n))]
        yield f(x['post'],6)
        yield f(x['new'],0)
        p=projection[n]
        yield f(p['new'],0)
        for v0 in p['rms'][:3]:yield f(v0,5)
        yield 'Sağlandı' if p['passed'] else 'Kayıp'
    return f"""<section id="duyarlilik">
<div class="eyebrow">14. seri · Duyarlılık · 3,00</div>
<h2>Hangi geçiş rengi oynatıyor?</h2>
<p>İki ara görüntüden ilkine P, ikincisine Q dedik. Yeni dört yöntemde P’nin tek başına değişmesi, geçmiş düzeltmesi ve güvene bağlı ışık terimi yokken son sınırlamadan önce yalnız ortak kanal seviyesini etkileyebiliyor. Q değiştiğinde böyle bir kısıt yok. Son sınırlama, geçmiş ve ışık hesabı ayrı hata üretebiliyor.</p>
<p>32.768 yeni merkezde üç kanal ve iki yön denendi. İlk üç sütun çiftinde tam güvenle bir kodu aşan renk adımı sayısı ve tepe büyüklüğü var. V3’ün iki kanal farkının da sabit kaldığı karşılaşma sayısı yalnız P değişince 162.196, yalnız Q değişince 2.424, ters yönde ikisi değişince 2.695.</p>
{table('Ayrı P ve Q etkileri',('P','Tepe','Q','Tepe','Ters','Tepe'),probe['names'],changed)}
<p class="small">İşlemci deneyi. Tam güvende iki başlangıç fazı aynı sonucu verdi. Güven sıfır olduğunda P değişiminde bütün yöntemlerde ilk fazda 4.372, ikinci fazda 4.412 olay görüldü. Bunlar oyun başına olay sıklığı değildir.</p>
<details open><summary>İnce çizgide geçmiş etkisini ayırma</summary>
<p>192 koşulda tam hesapla geçmiş düzeltmesi kapalı hesabı karşılaştırdık. Bu çizgi deneyinde güven tam, önceki merkez farkı bilinmiyor. Yukarıdaki tek kodluk deneyde ise tam güvende merkez farkı sıfırdı.</p>
{table('Çizgi tekrarları',('Renk','Geçmişsiz','Boş','Geçmişsiz'),NEW,colour)}
<p>Asıl çizgi deneyinde güvene bağlı ışık teriminin ağırlığı sıfır. Aşağıdaki ayrı karşılaştırmada geçmiş düzeltmesini kapatıp yalnız ışık ağırlığını değiştirdik. Sayılar iki çizgi rengi arasındaki yeni adımlar. Bu ayarlar ürün adayı değildir.</p>
{table('Işık teriminin ağırlığı',('0','0,25','0,50','0,75','1'),NEW,gap)}
</details>
<h2>Parlama bitince ilk karede ne kaldı?</h2>
<p>En büyük kayıp dört adayda da orta parlaklıktaki yüzeyde görüldü. İki karelik parlama sönünce Helium’un ilk kare hatası V3’ün iki katını aştı. İkinci karede hata V3’ün altına indi. Üçüncü karede V3 sıfıra döndü, dört adayda da iz kaldı.</p>
{table('İki karelik parlama sonrası hata · alt / mid / flash5',('1','2','3','4','5','6','Ortalama','Tepe'),list(light),ages)}
<details><summary>Yüzeye göre 18 ışık koşulu</summary>
<p>İki ağın her birinde aydınlanma, kararma ve parlamanın sönmesi ölçüldü. İlk altı karenin ortalama mutlak hatası ile V3’ten kötü koşul sayısı yan yana. Her koşulda 77.044 aynı ekran konumu izlendi.</p>
{table('Yazılımsal Vulkan · yüzeyler',('Koyu','Kayıp / 6','Orta','Kayıp / 6','Renkli','Kayıp / 6'),list(light),lighting)}
</details>
<h2>Yüzey açıldıktan sonraki ikinci kare</h2>
<p>Önceki 48 yarı saydam akışta, aynı noktanın iki ardışık karede açık olduğu çiftler incelendi. İz, boş duvar eşiyle mutlak farktır. Büyüme, kanal başına mutlak farkın artan kısmıdır. Renk adımları iki kare üst üste açık olan bütün noktalarda sayıldı.</p>
{table('Önce ve sonra',('İlk iz','Sonraki','Büyüme','Yeni renk','Kapalı ilk','Kapalı son','Büyüme','Yeni renk'),v['names'],pairs)}
<p class="small">Sağdaki dört sütunda yalnız yeni yöntemlerin geçmiş düzeltmesi kapatılmıştır. Eski kontroller sabittir. Her iki yarıda P ve Q girişleri değişmedi.</p>
<details><summary>43.200 karelik kamera deneyinde duruşlar</summary>
{table('Duruş hataları',('Doğru RGB','Kayıp / 32','Zaman','Kayıp / 32','Bozuk RGB','Kayıp / 32','Zaman','Kayıp / 32'),['V3','shield',*NEW],motion)}
</details>
<details open><summary>Sabit NVIDIA karşılaştırması, 288 bölge</summary>
{table('Yeni renk ve etki',('N3','N1','X RMS','Q RMS','X azaldı','Q azaldı','N3 kaybı / 288'),['V3','shield','ochre','axial','ellipse',*NEW],still)}
<p class="small">Dört adayın da N1 ortalaması V3’ten yüksek. N3 hatası yalnız Helium ve Horizon’da toplamda düştü. Tek sahnenin farklı stilleri kullanıldı.</p>
</details>
<details><summary>Son sınırın rengi nasıl değiştirdiği</summary>
<p>96 eğitim bölgesinde yalnız P’yi oynattık. İlk sütun sınırlama sonrası ham duyarlılık, ikinci sütun yuvarlanmış yeni adım sayısı. Diğer sütunlar, renk farklarını koruyan ortak RGB kaydırmasıyla yapılan ayrı bir deney. Eğitimde N1 en çok 7,46, X en az 14,03 ve Q en az 1,94 olmalı.</p>
{table('RGB kutusuna izdüşüm',('Duyarlılık','Yeni adım','Ortak yeni','Ortak N1','Ortak X','Ortak Q','Üç koşul'),NEW,clip)}
</details>
<details><summary>Beş grupta işlemci ve Vulkan farkı</summary>
<p>Aday başına 5.941.728 kanal. Ana tablodaki 1.337.976 kanallık karşılaştırma bu toplamın içindedir.</p>
{table('Sayısal doğrulama',('Tepe','İhlal','FP16 farkı','RGB8 farkı'),NEW,precision)}
</details></section>"""


def build():
    data=read('all')+sum((read(k+'_summary')[2:]for k in ('joint','tonal','flow','band','nullspace')),[])
    assert len(data)==57 and list(read('nullspace_regressions'))==NEW and all(read('nullspace_regressions').values())
    body=details()+view(data)+stage(data)+block(data,read('joint_extra'),read('tonal_extra'),read('energy_tonal'))
    page=render(data,read('extended'))
    a=page.index('Son seride Combined')
    b=page.index('Fiziksel ekran',a)
    page=page[:a]+('Horizon’da ilk ara görüntüyü tek başına değiştirmek tam güvenle yeni renk adımı üretmedi. '
                    'İkinci görüntü değişince 446, ince çizgilerde 536 yeni adım görüldü. ')+page[b:]
    assert page.count('<section id="toplam"')==1
    return (page.replace('<section id="toplam"',body+'<section id="toplam"')
            .replace('Sade V4 · Odak araştırması','Sade V4 · Duyarlılık')
            .replace("let active=candidates.find(r=>r.name==='relief')","let active=candidates.find(r=>r.name==='horizon')")
            .replace('Odak araştırması</small>','Duyarlılık</small>')
            .replace('<nav>','<nav><a href="#duyarlilik">Son deneyler</a>')
            .replace('Son ikisi NumPy ile Vulkan arasındaki', 'Son ikisi aday başına 1.337.976 kanalda NumPy ile Vulkan arasındaki')
            .replace('yazılımsal Vulkan karesi','yazılımsal Vulkan karesi · CI'))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    Path(sys.argv[1]).write_text(build())
