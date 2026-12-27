"""Offline view of the surface-isolation experiment and held-out measurements."""
import sys
from pathlib import Path
from summary import groups,read
from grovereport import chapter as grove,lock,support,diagnostics,spectrum,table,render,focus,details,view,stage,block,f

NEW=groups['crown'][1].split()
BOTH=['V3','shield','galena','mica','jasper','willow','larch',*NEW]

def chapter(data):
    energy=read('energy_crown')
    ex=read('crown_extra')
    med=ex['scenes']['canopy/event/fp16_rgb8']
    scene=read('canopy')
    rows={r['name']:r for r in data}
    lamp=read('crownlight')['report']
    age=read('crownage')['cases']
    probe=read('crownprobe')
    long=read('long_crown')
    def target(n):
        a=energy['test']['all']['methods'][n]
        for k in ('N1','N3','X','Q'):yield f(a[k],5)
        for style in ('standard','natural','cinematic'):
            yield f(energy['test']['styles'][style]['methods'][n]['N3'],4)
        yield f(a['N3_worse'],0)
    def glow(n):
        a=lamp[n]
        for k in ('age1','age2','age3','first6'):yield f(a[k]['avg'],5)
        yield f(a['first6']['worse'],0)
        yield f(a['first6']['delta'],5)
        yield a['first6']['worst'] if n!='V3' else '—'
    def panel(*items,field='values'):
        def row(n):
            j=scene['names'].index(n)
            for zone,k in items:
                value=med[zone][k][field][j]
                yield f(value,0 if field=='losses' or k.startswith('new_') else 5)
        return row
    def wall(n):
        for key in ('flatTrail','flatFluct','textureTrail','textureFluct','wallTrail','wallFluct','hueNew','emptyNew'):
            yield f(rows[n][key],0 if key.endswith('New') else 5)
    def worst(n):
        j=scene['names'].index(n)
        for kind in ('patch_growth','frame_growth'):
            _,a,b,c,t,x,y=scene['peaks']['fp16_rgb8']['all'][kind][j]
            yield list(scene['cases'])[c]
            yield str(t)
            if x>=0:yield str((x,y))
            yield f(a,4)
            yield f(b,4)
    def retained(n):
        for tag,mask,k in [('chase','partial','mae'),('glint','glint_hair','mae'),('driftwall','reveal','trail'),
                           ('fern','stem','mae'),('ridge','cut','mae')]:
            j=names[tag].index(n)
            score=ex['scenes'][tag+'/event/fp16_rgb8'][mask][k]
            yield f(score['values'][j],4)
            yield f(score['losses'][j],0)
    def flag(n):
        j=NEW.index(n)
        for b in ('0.0','0.25','0.5','0.75','1.0'):
            r=[age[f'{b}/{s}/0.0/1.0']['all'] for s in (0,1)]
            yield ' / '.join(f(v['new'][j],0)for v in r)
        yield f(max(z['all']['rounded_peak'][j]for z in age.values()),0)
    def perturb(n):
        j=probe['names'].index(n)
        for level in ('100','75','50','25','0'):
            r=probe['ordinary']['results']['P'][level]
            yield ' / '.join(f(r[k]['all']['new'][j],0)for k in ('0','1'))
    def duration(n):
        j=long['names'].index(n)
        for k in ('exact/stop','degraded/stop'):
            for label in ('rgb','temporal'):
                entry=long['groups'][k][label]
                yield f(entry['mean'][j],4)
                yield f(entry['worse'][j],0)
    def parity(n):
        a=ex['parity'][n]['overall']
        yield f(a['max_rgb8'],8)
        for k in ('over_limit','fp16_changed','rgb8_changed'):yield f(a[k],0)
        for k in ('math','reads','writes','barriers'):yield f(rows[n][k],0)
    names={tag:read(tag+'_crown')['names'] for tag in ('chase','glint','driftwall','fern','ridge')}
    gate=read('gateaudit')['groups']
    def response(name):
        key={'Geçmiş yok':'unused','Merkez boş':'empty'}.get(name,name)
        for t in ('flat','dark_rise'):
            r=gate[t][key]
            for k in ('age1','age2','first6','temporal'):yield f(r[k]['mean'],5)
    assert scene['names']==BOTH
    tests=(('all','mae'),('all','temporal'),('flat_reveal','trail'),('actor_reveal','trail'),
           ('flat_trail','pair_error'),('brake','mae'),('restart','mae'),('final','mae'))
    titles=('RGB','Zaman','Düz duvar','Karakter','Ardıl fark','Fren','Yeniden','Duruş')
    return f"""<section id="yuzey">
<div class="eyebrow">20. seri · Yeni yüzey · 3,00</div>
<h2>Geçmiş geri geldiğinde düzeltme ne kadar sürmeli?</h2>
<p>Elm ile Cedar aynı renk eğrisini kullandı. Cedar, yeni yüzey işaretine göre ikinci bir düzeltme yaptı. Pine ile Spruce aynı karşılaştırmayı farklı bir renk eğrisiyle tekrarladı. Dört yöntemde de geçişi engelleyen kayıplar var.</p>
<h3>Koyu yüzeyler ve renkli duvar · Yazılımsal Vulkan</h3>
<p>Her yüzeyde önce iz, sonra dalgalanma gösteriliyor. Son iki sütun, ince çizginin rengi değiştiğinde ve çizgi kaldırıldığında V3 sabitken beliren renk adımlarını sayıyor. Düşük değer daha iyi.</p>
{table('Düz, dokulu ve renkli yüzeyler',('Düz iz','Dalga','Doku izi','Dalga','Duvar izi','Dalga','Renk','Boş'),BOTH,wall)}
{table('Işık geçişi',('İlk','İkinci','Üçüncü','Altı kare','Kayıp / 18','Artış','Koşul'),BOTH,glow)}
<p>İkinci tablo 18 ışık olayının ilk üç karesini ve altı kare ortalamasını ayırıyor. Son iki sütun V3’e göre en büyük ortalama artışı ve hangi olayda oluştuğunu gösteriyor.</p>
<p>Elm’in 42 çizgi rengi ve 44 boş zemin sıçraması doğrudan 8 bite çevrildiğinde de aynı yerlerde oluştu. Jasper’ın çizgi renginde kaybettiği 74 konumun tamamı düzeldi. Yeni 42 olay başka konumlarda gerçekleşti.</p>
<h3>Yeni yüzey işaretini tek başına değiştirdik</h3>
<p>İşlemci sınavında 32.768 merkezin renkleri ve geçmişleri sabit. Yeni yüzey işareti sıfırdan bire çıkarken V3 rengi değişmedi. Sütunlar eksik katkı oranını, her hücre sırasıyla iki fazdaki bir koddan büyük renk adımlarını gösteriyor. Son sütun bütün geçişlerin en yüksek adımı. Bu yapay sınav, oyun içinde görülme sıklığını ölçmüyor.</p>
{table('Yeni yüzey adımları',('0','¼','½','¾','1','Tepe'),NEW,flag)}
<details><summary>İlk katkıyı tek kod değiştirdiğimizde</summary>
<p>Burada yeni yüzey işareti sabit. Güven düzeylerine göre V3’te sabit kalan renklerde bir kodu aşan adımlar sayıldı.</p>
{table('Güven ve faz',('Tam','¾','½','¼','Sıfır'),NEW,perturb)}
</details>
<h3>Canopy · Hareketli karakter, gölge ve bitki örtüsü</h3>
<p>Yeni işlemci sınavı 32 koşul, 928 kare ve 425.600 merkez içeriyor. Olay, parlaklığı eşlenmiş farklı renk ve temiz duvar ayrı yürütüldü. Düz duvar ve karakter sütunları yeni açılan yerdeki izi ölçüyor. Ardıl fark, karakter geçtikten sonra temiz duvar ile arasındaki hata. Dört adayın hepsi zamansal hatayı 32 koşulun tamamında azalttı. Aynı koşulların her birinde ortalama renk hatası ve duruş sonrası hata arttı.</p>
{table('Canopy ortalama',titles,BOTH,panel(*tests))}
<details><summary>V3’ten kötü koşul sayısı ve en kötü bölgeler</summary>
{table('Canopy kayıpları',titles,BOTH,panel(*tests,field='losses'))}
{table('En büyük hata artışı',('Alan koşulu','Kare','Merkez','V3','Aday','Kare koşulu','Kare','V3','Aday'),NEW,worst)}
</details>
{table('Ayrıntı ve yerel renk',('Saç','Bitki','İnce','Kenar hatası','Renk sızıntısı','Sabit adım','Hareketli adım'),BOTH,panel(('hair','mae'),('plant','mae'),('thin','mae'),('all','detail'),('hue_near','leak_colour'),('still_near','new_fixed_colour'),('aligned_motion','new_moved_colour')))}
<details><summary>Geçmiş beş sahne ve 43.200 karelik duruş sınavı</summary>
<p>Her ölçümün ardından 32 koşuldan kaçında kayıp olduğu geliyor. Chase kısmi güveni, Glint saçta parlamayı, Driftwall açılan izi, Fern bitki sapını ve Ridge kesme anını gösteriyor.</p>
{table('Eski sahneler',('Chase','Kayıp','Glint','Kayıp','Driftwall','Kayıp','Fern','Kayıp','Ridge','Kayıp'),['V3','shield',*NEW],retained)}
{table('Duruş',('Doğru RGB','Kayıp','Zaman','Kayıp','Bozuk RGB','Kayıp','Zaman','Kayıp'),['V3','shield',*NEW],duration)}
</details>
<h3>Gerçek NVIDIA görüntüsü · Ayrılmış 288 bölge</h3>
<p>Aynı Witcher 3 sahnesindeki üç görüntü tarzının sabit kareleri. N1 ve N3 ilgili NVIDIA görüntüsüne uzaklık. X ve Q iki girişe mesafeyi gösteriyor. Son sütun N3’te V3’e göre kaybedilen bölgeler. Hareketli NVIDIA verisi eksik.</p>
{table('Sabit görüntü hatası',('N1','N3','X','Q','Standart','Doğal','Sinematik','Kayıp'),BOTH,target)}
<h3>Yeni yüzey düzeltmesini ne zaman durdurmalı?</h3>
<p>İki ek tanıda yalnız Cedar’ın düzeltme süresi değişti. İlkinde geçmiş çevresiyle birlikte kullanılamıyorsa, ikincisinde merkez güveni tam sıfırsa düzeltme çalışıyor. Her olay için aynı merkezler altı kare izlendi. Düz duvar sütunları dört hareket koşulu, ışık sütunları koyu zemindeki iki aydınlanma koşulu. Üstteki sekiz koşullu duvar ölçümünün örnek grubu farklı.</p>
{table('Yerel Vulkan tanısı',('Düz 1','Düz 2','Düz ort.','Düz zaman','Işık 1','Işık 2','Işık ort.','Işık zaman'),['V3','elm','cedar','Geçmiş yok','Merkez boş'],response)}
<p>İlk duvar karesindeki hatayı iki müdahale de korudu. Merkez güveni döndüğünde durmak, ikinci kareden itibaren Elm’in değerlerini geri getirdi. Düz duvarda zamansal hata dört koşulun üçünde V3’ü geçti. İki ek tanı, aday sıralamasının dışında.</p>
<h3>Hesap doğruluğu ve maliyet</h3>
<p>On veri grubunda toplam 41.117.568 kanal denetlendi. Ham hata sınırı 0,0001 kod. Son dört sütun derlenmiş shader’ın statik sayıları. V3 için sırasıyla 10.754, 674, 131 ve 15. Fiziksel ekran kartında hız ve gecikme henüz ölçülmedi.</p>
<p>Önceki serinin 192 Vulkan kontrol satırından 57’si farklı çıkmıştı. Yerel Mesa ve LLVM sürümlerini GitHub ile eşleyerek aynı ikililerle tekrar ettiğimizde 192 satır da eşleşti. İlk koşunun kaydı korundu.</p>
{table('Sayısal denetim',('Tepe','Aşım','FP16','RGB8','Matematik','Okuma','Yazma','Bariyer'),NEW,parity)}
</section>"""

def build():
    data=read('all')+sum((read(k+'_summary')[2:] for k in
                           ('joint','tonal','flow','band','nullspace','gap','spectrum','support','lock','grove','crown')),[])
    assert len(data)==81 and list(read('crown_regressions'))==NEW and all(read('crown_regressions').values())
    body=chapter(data)+grove(data)+lock(data)+support(data)+diagnostics()+spectrum(data)+focus(data)+details()+view(data)+stage(data)+block(data,read('joint_extra'),read('tonal_extra'),read('energy_tonal'))
    page=render(data,read('extended'))
    a=page.index('Son seride Combined')
    b=page.index('Fiziksel ekran',a)
    page=page[:a]+('Elm’de N3 hatası 4,05875’ten 4,02160’a indi. '
                    'Sabit görüntüde N1 hatası arttı ve hareket sınavlarında yeni renk adımları çıktı. ')+page[b:]
    assert page.count('<section id="toplam"')==1
    return (page.replace('<section id="toplam"',body+'<section id="toplam"')
            .replace('Sade V4 · Odak araştırması','Sade V4 · Yeni yüzey')
            .replace("let active=candidates.find(r=>r.name==='relief')","let active=candidates.find(r=>r.name==='elm')")
            .replace('Odak araştırması</small>','Yeni yüzey</small>')
            .replace('<nav>','<nav><a href="#yuzey">Son deneyler</a>')
            .replace('Son ikisi NumPy ile Vulkan arasındaki','Son ikisi aday başına 1.337.976 kanalda NumPy ile Vulkan arasındaki')
            .replace('yazılımsal Vulkan karesi','yazılımsal Vulkan karesi · CI'))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    Path(sys.argv[1]).write_text(build())
