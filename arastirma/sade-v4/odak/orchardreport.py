"""Read-only, offline 3.00 comparison. Keep earlier experiments accessible in the same view."""
import sys
from pathlib import Path
from summary import groups,read
from boughreport import chapter as bough,glade,crown,grove,lock,support,diagnostics,spectrum,table,render,focus,details,view,stage,block,f

NEW=groups['orchard'][1].split()
BOTH=['V3','shield','hazel','aspen',*NEW]

def chapter(data):
    energy=read('energy_orchard')
    ex=read('orchard_extra')
    med=ex['scenes']['loopshade/event/fp16_rgb8']
    scene=read('loopshade')
    rows={r['name']:r for r in data}
    lamp={**read('boughlight')['report'],**read('orchardlight')['report']}
    age=read('orchardage')['cases']
    probe=read('orchardprobe')
    long=read('long_orchard')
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
    def retained(n):
        for tag,mask,k in [('chase','partial','mae'),('glint','glint_hair','mae'),('driftwall','reveal','trail'),
                           ('fern','stem','mae'),('ridge','cut','mae'),('canopy','actor_reveal','trail'),('prism','reveal','trail'),('latticewall','final','mae')]:
            j=names[tag].index(n)
            score=ex['scenes'][tag+'/event/fp16_rgb8'][mask][k]
            yield f(score['values'][j],4)
            yield f(score['losses'][j],0)
    def flag(n):
        j=NEW.index(n)
        for b in ('0.0','None','0.25','0.5','0.75','1.0'):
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
    names={tag:read(tag+'_orchard')['names'] for tag in ('chase','glint','driftwall','fern','ridge','canopy','prism','latticewall')}
    def channel(n):
        k='single' if n=='olive'else 'fork'
        for pair in read('orchardjac')['rows'].values():
            r=pair[k]
            yield f(r['colour']['byte_colour'],0)
            yield f(r['rgb']['byte_rgb'],0)
            yield f(r['rgb']['ideal_rgb'],0)
    def walls(n):
        for k in ('base/flat/walk30','base/flat/walk60','alt/flat/walk30','alt/flat/walk60'):
            r=local[k]
            values=r['scores'][n]['all']
            yield f(sum(values['absolute'])/(18*r['counts']['all']),5)
            yield f((sum(values['movement'])/(15*r['counts']['all']))**.5,5)
    local=read('surface_orchard')['records']
    tests=(('all','mae'),('all','temporal'),('all','rg'),('all','bg'),
           ('full_wrong','mae'),('reveal','trail'),('shadow','mae'),('glare','mae'),('final','mae'))
    titles=('RGB','Zaman','R−G','B−G','Yanlış rehber','İz','Gölge','Parlama','Sabit')
    def region(n):
        j=scene['names'].index(n)
        p=scene['peaks']['fp16_rgb8']['all']
        for kind in ('pixel_growth','patch_growth','frame_growth'):
            up,a,b,c,t,x,y=p[kind][j]
            yield list(scene['cases'])[c]
            yield str(t)
            if kind!='frame_growth':yield str((x,y))
            yield f(up,4)
    camera=read('orchard_motion')['scores']['pan']
    def pan(n):
        for k in ('temporal','during','stop'):
            yield f(camera[n][k]['avg'],5)
            yield f(camera[n][k]['V3']['worse'],0)
    def tail(n):
        d=energy['tail_orchard']['test'][n]
        for part in ('projected','stored_vs_stored'):
            a=d[part]
            yield f(a['tail'],5)
            yield f(a['worst'],5)
            for v in a['lost']:yield str(v)
    err=read('pairerror')['records']
    def parts(zone,metric='rgb'):
        r=err['fp16_rgb8/'+zone+'/'+metric]
        def row(n):
            j=scene['names'].index(n)
            for a in r['stage_mse']:yield f(a[j]**.5,5)
            for a in r['contribution']:yield f(a[j],5)
        return row
    held=read('heldfield')['groups']['stored']
    def nexttest(n):
        a=held['all'][n]
        for k in ('rms','mae','detail'):yield f(a[k],5)
        yield f(held['dark'][n]['rms'],5)
        for k in ('reverse','defined','silent'):yield f(a[k],0)
        yield str(a['worse']['V3']['rms'])
    def families(n):
        for family in ('ambient','focus','flare','bounce'):
            yield f(held[family][n]['rms'],5)
        a=held['all'][n]
        yield a['worst_rms'][0]
        yield f(a['worst_rms'][1],5)
    nextnames=('V3','shield','aspen','olive','plum','fixed/0.25','turn/0.25','turn/1','guard.turn')
    fast=read('fastpair')['summary']
    assert fast['different']==0 and fast['channels']==13264080
    assert (fast['paths']['all']['original'],fast['paths']['all']['shared'])==(7655488,6921600)
    forced=read('wallspan')['results']
    transitions=read('wallcontrast')['records']
    first=read('earlycontrast')['records']
    assert list(forced)==list(first)==list(transitions)
    def contrast_cells(data):
        def cells(name):
            for net in ('base','alt'):
                for speed in (30,60):
                    s=data[f'{net}/flat/walk{speed}']['means'][name]
                    for stat in ('mae','temporal'):yield f(s[stat],5)
        return cells
    def lower(name):
        prefix='base' if name=='ilk ağ' else 'alt'
        r=forced[prefix+'/flat/walk60']
        for k in ('V3','fixed'):
            yield str(r['trail'][k]['total'])
        for k in ('V3','plum','integer','menu'):
            yield str(r['step'][k]['total'])
        yield r['step']['integer']['worse']
    newfields=read('bandfield')['hybrid']['groups']['stored']['all']
    def fieldrow(name):
        r=newfields[name]
        for stat in ('rms','mae','detail'):yield f(r[stat],4)
        yield r['worse']['V3']['rms']
        yield r['worse']['V3']['mae']
        yield r['reverse']
        yield r['defined']
    localcols=('İlk 30 iz','Dalga','İlk 60 iz','Dalga','İkinci 30 iz','Dalga','İkinci 60 iz','Dalga')
    labels=('A RMS','B RMS','C RMS','A katkı','Çift katkısı','Geçmiş katkısı')
    return f"""<section id="ikieksen">
<div class="eyebrow">23. seri · İki renk ekseni · 3,00</div>
<h2>İki kez aynı kadraja dönünce ne kalıyor?</h2>
<p>Dört aday da eski kadraja dönünce ortalama farkı azalttı. Kamera durduğunda hedef görüntüye uzaklık 32 koşulun tamamında V3’ün üzerinde kaldı. Bu nedenle geçiş yapılmadı.</p>
<h3>Yazılımsal Vulkan · Duvar, doku ve ışık</h3>
<p>Olive ve Cherry ilk geçişteki değişimden renk hesaplar. Plum ve Quince iki değişimin toplamına ikinci bir eğri uygular. Cherry ve Quince ayrıca geçmiş geçersizken hatanın güncel katkı doğrultusundaki kısmını düzeltir.</p>
{table('Yüzeyler ve çizgiler',('Düz iz','Dalga','Doku izi','Dalga','Duvar izi','Dalga','Renk','Boş'),BOTH,wall)}
<p>İlk altı sütun iki ağda iz ve dalgalanmayı RGB8 koduyla gösterir. Son iki sütun CPU’da ince çizginin rengi değişirken ve çizgi kaybolurken V3 sabit kaldığı halde oluşan yeni renk adımlarını sayar.</p>
{table('Altı karede ışık hatası',('İlk','İkinci','Üçüncü','Ortalama','Kayıp / 18','En büyük artış','Koşul'),BOTH,glow)}
<details><summary>İki ağda 30 ve 60 kare/sn hızlarında düz duvar</summary>
<p>Aynı girdilerde olaylı akıştan olaysız eş çıkarıldı. Her sütun çiftinde altı karede ortalama mutlak iz ve beş adımda zamansal RMS var. Bu hızlar senaryonun girdi hızlarıdır.</p>
{table('Yerel Vulkan tekrarı',('İlk 30','RMS','İlk 60','RMS','İkinci 30','RMS','İkinci 60','RMS'),['V3','aspen',*NEW],walls)}
</details>
<h3>İlk iki kare neden önemli?</h3>
<p>60 kare/sn’de açılan düz duvarın her ağda 4.746 merkezini izledik. İlk açık karede hiçbir merkezde kullanılabilir geçmiş yok. Geçerli geçmiş isteyen geç düzeltme ikinci karede 348, üçüncüde 3.860, daha sonra 4.746 merkezi etkileyebiliyor.</p>
<p>İkinci ağda yalnız geç düzeltmenin erişemediği hataların toplamı <strong>6.715</strong> kod. V3’ün altı yaştaki toplamı <strong>4.841</strong>. Geç aşamadaki her hatayı yok etmek bile bu açığı kapatmıyor.</p>
{table('60 kare/sn · toplam hata',('V3 iz','Sabit iz','V3 kareler toplamı','Plum','Serbest alt sınır','Dört seçenek','Yerel kayıp'),('ilk ağ','ikinci ağ'),lower)}
<p>İz mutlak kod toplamı, dalgalanma beş değişimdeki kanal farklarının kareleri toplamıdır. Serbest hesap geç düzeltme etkin olduğunda herhangi bir tamsayıya izin veriyor. Dört seçenekli hesap geleceği bilerek her adreste ve her yaşta en iyi RGB üçlüsünü seçebiliyor. İkisi de çevrimdışı alt sınır. Yerel kayıp, serbest hesapta bile V3’ü aşan adres sayısıdır.</p>
<details open><summary>Dört geç düzeltme ve dört erken düzeltme</summary>
<p>Bu iki tabloda iz ortalama mutlak hata, dalgalanma zamansal RMS değeridir. Düşük değer iyi. Geç deneyde Plain son taşıma adımını kaldırır. Full duvar öncesi iki katkıyı kullanır. Phase yalnız yenilenen katkıyı taşır.</p>
{table('Geçerli geçmişle düz duvar',localcols,('V3','aspen','plum','plain','full','phase'),contrast_cells(transitions))}
<p>Erken deneyde güvenilir geçmiş yokken ve boşluk sıfırken Fresh yenilenen katkıyı, Other diğer katkıyı, Whole ikisini duvar öncesinden alır. Plum’ın geç hesabı bütün kollarda aynı kaldı. Her deney kendi başına 768 yerel yazılımsal Vulkan karesidir. CI toplamına eklenmedi.</p>
{table('Geçmiş oluşmadan önce düz duvar',localcols,('V3','aspen','plum','fresh','other','whole'),contrast_cells(first))}
</details>
<h3>Bağımsız CPU sınavı · İki dönüş, gölge ve parlama</h3>
<p>32 koşulda üç eş akış, akış başına 816 kare. İlk iki sütun mutlak RGB hatası ve hareketle eşlenen hata farkının RMS değeridir. Son sütunda kamera durmuştur. İz için karakterli ve karaktersiz görüntülerin farkı ölçülür.</p>
{table('Dönüş sahnesi',titles,BOTH,panel(*tests))}
{table('V3’ten kötü koşul sayısı',titles,BOTH,panel(*tests,field='losses'))}
<p>İki dönüşte de giriş ve hedef aynı fazdaki başlangıç görüntüsüyle aynıdır. İlk üç sütun başlangıca ve iki dönüşün birbirine göre mutlak farkını gösterir. Sonraki sayılar V3’ün sabit kaldığı yerlerde bir kodu aşan yeni olaylardır.</p>
{table('Önceki karelerin etkisi',('Dönüş 1','Dönüş 2','İki dönüş arası','Yeni RGB','Yeni renk','Duruşta yeni RGB','Duruşta yeni renk'),BOTH,panel(('home1','cycle_rgb'),('home2','cycle_rgb'),('home2','between_rgb'),('home2','new_between_rgb'),('home2','new_between_colour'),('final','new_step'),('final','new_colour')))}
<details><summary>Duruş hatasının bileşenleri</summary>
<p>A iki geçişi de güncel kareden hesaplar. B taşınan çifti tam güvenle gösterir. C adayın gerçek çıktısıdır. Son üç sütun A hatası, B−A ve C−B’nin son hatayla ortalama iç çarpımlarıdır. Toplamları C RMS’nin karesidir. Negatif katkı diğer bir hatayı telafi eder. A yalnız tanıda ek ağ geçişi kullanır.</p>
{table('Kamera durduğunda',labels,BOTH,parts('final'))}
{table('Son karede',labels,BOTH,parts('last'))}
{table('Hareketle eşlenen hata değişimi',labels,BOTH,parts('all','temporal'))}
</details>
<details><summary>En kötü piksel, bölge, kare ve önceki sekiz sahne</summary>
<p>V3’e göre en büyük hata artışı ve bulunduğu yer. Kare ve merkez koordinatları sıfırdan başlar. Bölge 5 × 5 pikseldir.</p>
{table('Tepe artışlar',('Piksel koşulu','Kare','Merkez','Artış','Bölge koşulu','Kare','Merkez','Artış','Kare koşulu','Kare','Artış'),NEW,region)}
<p>Önceki sahnelerde her değerden sonra V3’e göre kayıp görülen koşul sayısı verildi. Toplam 32 koşul var.</p>
{table('Önceki sahneler',tuple(k for n in ('Chase','Glint','Driftwall','Fern','Ridge','Canopy','Prism','Latticewall')for k in (n,'Kayıp')),['V3','shield',*NEW],retained)}
{table('Yazılımsal Vulkan · Kamera hareketi ve duruşu',('Zaman','Kayıp / 12','Hareket','Kayıp / 12','Duruş','Kayıp / 12'),BOTH,pan)}
{table('43.200 karede kamera duruşu',('Doğru RGB','Kayıp','Zaman','Kayıp','Bozuk RGB','Kayıp','Zaman','Kayıp'),['V3','shield',*NEW],duration)}
</details>
<h3>Gerçek NVIDIA görüntüleri · Ayrılmış 288 bölge</h3>
<p>Aynı Witcher 3 sahnesindeki üç stil ve iki NVIDIA referansı. X girişe, Q ikinci geçişe uzaklık. Stil sütunları N3 hatasını, son sütun bu hatanın V3’ü aştığı bölge sayısını gösteriyor. Hareketli referans ölçülmedi.</p>
{table('Sabit kare',('N1','N3','X','Q','Standart','Doğal','Sinematik','Kayıp'),BOTH,target)}
<p>En büyük 72 değer iki hedefteki 576 bölgesel kayıptan seçildi. Bölge kaybı, MSE farkının V3 bölge MSE artı bire oranıdır. Sağ yarıda aday ve V3 birlikte FP16 ve RGB8’e yuvarlandı. Kayıp sayısı her hedefte 288 üzerinden verilir.</p>
{table('Bölge dağılımı',('En kötü 72','Tepe','N1 kayıp','N3 kayıp','Saklı 72','Tepe','N1 kayıp','N3 kayıp'),['V3','hazel','aspen',*NEW],tail)}
<h3>Yerel renk sıçramaları</h3>
<p>P birinci, Q ikinci geçiş. Ters harekette aynı kanal iki girişte zıt yönde bir kod oynuyor. Her üçlüde ilk değer, V3 renk farkları sabitken yeni renk adımı. İkinci ve üçüncü değerler, V3 RGB sabitken gerçek çıkışta ve kuramsal ortak yuvarlamada bir kodu aşan RGB adımları. Kuramsal hesapta kutu ve FP16 uygulanmadı.</p>
{table('Tek kanal ve ortak parlaklık',('P renk','RGB','Ortak','Q renk','RGB','Ortak','Ters renk','RGB','Ortak'),NEW[::2],channel)}
<details><summary>Hareket güveni ve yüzeyin açılması</summary>
<p>Hücrelerde iki faz ayrı veriliyor. Üst tabloda P değişirken geçmişin güveni, alt tabloda tüm renk girdileri sabitken yalnız yüzeyin açılma işareti değişti. Son sütundaki tepe RGB8 kodudur.</p>
{table('Geçmişe güven',('%100','%75','%50','%25','%0'),NEW,perturb)}
{table('Yeni yüzey işareti',('Geçerli','Geçersiz','%75','%50','%25','%0','Tepe'),NEW,flag)}
</details>
<h3>Sayısal doğrulama ve maliyet</h3>
<p>Her adayda 13 giriş grubunda 13.264.080 kanal karşılaştırıldı. Ham fark sınırı 0,0001 kod. V3’ün statik maliyeti 10.754 matematik işlemi, 674 okuma, 131 yazma ve 15 bariyer. Bu sayım fiziksel GPU süresini veya gecikmeyi ölçmüyor.</p>
{table('CPU ve yazılımsal Vulkan',('Tepe','Aşım','FP16','RGB8','Matematik','Okuma','Yazma','Bariyer'),NEW,parity)}
<p>Quince’in bir kanalında CPU 43, Vulkan 42 verdi. Ayrı bir Plum denemesinde iki ton hesabı tek döngüye alındı. 13.264.080 kanalda Vulkan sonuçlarının bitleri değişmedi. Ton hesabı 7.655.488 yerine 6.921.600 kez çalıştı. Bu sentetik oran gerçek FPS kazancını göstermez.</p>
<h3>Sonraki deney · Üçüncü katkının yönü</h3>
<p>İki katkı arasındaki yön ve ölçek değişiminden üçüncü adımı kestirdik. İlk çözümde dönüş ağırlığı 1 olan deneme 105 eğitim kontrolünün 22’sinde kaldı. Guard.turn aynı kontrollerin tamamını geçen yeni çözüm. Bunlar henüz hareket sınavına girmemiş CPU hesaplarıdır.</p>
{table('72 yeni koşulda saklanan RGB',('RMS','Mutlak','Ayrıntı','Koyu RMS','Ters yön','Tanımlı','Sıfır tahmin','Kayıp / 72'),nextnames,nexttest)}
<p>Guard.turn’ın RMS değeri V3’ten düşük olsa da 46 koşulda daha yüksek. Ters yön yalnız gerçek ve tahmin edilen iki katkı da sıfırdan farklıysa sayılır. Sonuçlar bir oyun karesi veya NVIDIA ölçümü değildir.</p>
<details><summary>Dört bağımsız dönüşümde en büyük kayıp</summary>
{table('Aile başına RMS',('Ortam ışığı','Netlik','Parlama','Yansıma','En kötü koşul','RMS'),nextnames,families)}
</details>
<h3>Yansıma ve 72 farklı karma yüzey</h3>
<p>Zero ve Low aynı yansımanın parlaklık bilgisini kullanıyor. Low ayrıca renk yönüne 1/32 ağırlık veriyor. Bu CPU deneyinin girişleri yukarıdaki 72 koşuldan ayrıdır. Her iki model ortalama RMS değerini düşürdü. İkisinde de ortalama mutlak hata arttı.</p>
{table('Ayrı karma yüzeyler',('RMS','Mutlak','Ayrıntı','RMS kaybı','Mutlak kayıp','Ters yön','Tanımlı'),('V3','shield','aspen','olive','plum','guard.turn','zero','low'),fieldrow)}
<p>Yansımanın ham renk sınırı dört modelde 589.824 adımın tamamında korundu. Low için P hareketinde V3’ün rengi sabitken saklanan renk farkının bir kodu aştığı adım sayısı CPU’da 1.707, yazılımsal Vulkan’da 1.709. Bu nedenle ham sınır, görüntü kabulü için yeterli olmadı.</p>
</section>"""

def build():
    data=read('all')+sum((read(k+'_summary')[2:] for k in
                           ('joint','tonal','flow','band','nullspace','gap','spectrum','support','lock','grove','crown','glade','bough','orchard')),[])
    assert len(data)==93 and list(read('orchard_regressions'))==NEW and all(read('orchard_regressions').values())
    body=chapter(data)+bough(data)+glade(data)+crown(data)+grove(data)+lock(data)+support(data)+diagnostics()+spectrum(data)+focus(data)+details()+view(data)+stage(data)+block(data,read('joint_extra'),read('tonal_extra'),read('energy_tonal'))
    page=render(data,read('extended'))
    a=page.index('Son seride Combined')
    b=page.index('Fiziksel ekran',a)
    page=page[:a]+('Plum, koyu dokuda iz ve dalgalanmayı azalttı. Düz yüzeyde ikisi de arttı. '
                    'NVIDIA’nın üçüncü görüntüsüne ortalama hata düştü, ilk görüntüsüne hata arttı. ')+page[b:]
    assert page.count('<section id="toplam"')==1
    local_style='''#ciftgecis h3{margin:30px 0 10px;letter-spacing:-.02em}
#ciftgecis h2{margin-bottom:12px}
#ciftgecis .scroll+ p,#ciftgecis .scroll+details,#ciftgecis details+p{margin-top:16px}
#ciftgecis details{margin-top:20px}
#ciftgecis summary{line-height:1.4}
#ciftgecis summary+p{margin-top:14px}
#ciftgecis p{max-width:95ch}
#ciftgecis th:not(:first-child),#ciftgecis td{font-variant-numeric:tabular-nums;text-align:right}
'''
    local_style+=local_style.replace('ciftgecis','ikieksen')
    page=page.replace('</style>',local_style+'</style>',1)
    return (page.replace('<section id="toplam"',body+'<section id="toplam"')
            .replace('Sade V4 · Odak araştırması','Sade V4 · İki renk ekseni')
            .replace("let active=candidates.find(r=>r.name==='relief')","let active=candidates.find(r=>r.name==='plum')")
            .replace('Odak araştırması</small>','İki renk ekseni</small>')
            .replace('<nav>','<nav><a href="#ikieksen">Son deneyler</a>')
            .replace('Son ikisi NumPy ile Vulkan arasındaki','Son ikisi aday başına 1.337.976 kanalda NumPy ile Vulkan arasındaki')
            .replace('yazılımsal Vulkan karesi','yazılımsal Vulkan karesi · CI'))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    Path(sys.argv[1]).write_text(build())
