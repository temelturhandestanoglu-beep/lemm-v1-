"""Offline view of the surface-isolation experiment and held-out measurements."""
import sys
from pathlib import Path
from summary import groups,read
from crownreport import chapter as crown
from grovereport import chapter as grove,lock,support,diagnostics,spectrum,table,render,focus,details,view,stage,block,f

NEW=groups['glade'][1].split()
BOTH=['V3','shield','willow','larch','elm','cedar',*NEW]

def early():
    methods={'V3':'V3','Beech':'beech','Yarım':'halfway','1 kod':'limit1','2 kod':'limit2'}
    walls=read('pairlimit')['records']
    def pair(m):
        for k in ('base/flat/walk30','base/flat/walk60','alt/flat/walk30','alt/flat/walk60'):
            r=walls[k]
            z=r['scores'][methods[m]]['all']
            yield f(sum(z['absolute'])/(r['n']*18),5)
            yield f((sum(z['movement'])/(r['n']*15))**.5,5)
    laws=read('crossroom')['trials']
    ramp=read('codewalk')
    bank=read('roomstep')
    def surfaces(m):
        t=laws[m]['history'][-1]
        yield f(sum(k!=0 for k in t['weights']),0)
        yield str(105-t['miss'])+'/105'
        i=bank['names'].index(m)
        for tag in ('P','Q'):
            for key in ('rgb','colour'):
                yield f(bank['results'][tag][key]['stable']['over'][i][-1],0)
        for k in ('new','hue'):yield f(ramp['rows'][m][k],0)
    return f"""
<h3>Geçmiş yeniden kullanılabildiğinde</h3>
<p>Önceki duvar düzeltmesinin hemen öncesinde hesaplanan iki değere birlikte yaklaşmayı denedik. Yarım aktarım, geçerli geçmiş ve hareketsiz merkezlerde Beech’in aynı karedeki iki ara değerini eşit oranda değiştiriyor. Sonraki iki deneme bu adımı 1 ve 2 kodla sınırlıyor. Bu üç yol ana aday sayısına dahil edilmedi.</p>
{table('Düz duvarda iz ve dalgalanma',('Ana 30 iz','Dalga','Ana 60 iz','Dalga','Alt 30 iz','Dalga','Alt 60 iz','Dalga'),list(methods),pair)}
<p>İki yerel deneyin her biri 576 yazılımsal Vulkan karesi içeriyor. Yarım aktarımda ortalama iz ve dalgalanma sekiz koşulun tamamında V3’ün altında kaldı. Koyu dokuda V3’e göre en kötü 5 × 5 geçiş hatası artışı ikinci ağda Beech için 67, yarım aktarımda 158 ve bir kod sınırında 109 kod². Sınırlar dört düz duvar koşulundaki RGB8 çıktısını değiştirmedi.</p>
<h3>Parlaklık ve renk sınırları</h3>
<p>Aynı pikselde kanalların birbirini nasıl etkilediğini değiştirdik. CPU’da üç model, 96 eğitim bölgesinde 105 kontrolün hepsini geçti. Sonraki sütunlar V3 sabitken bir kodu aşan değişimleri sayıyor. P ve Q için tek geçişin kanalını oynattık. Son iki sütunda bir Q kanalı sıfırdan 255’e yürüdü.</p>
{table('Altı eğitim modeli ve yerel renk olayları',('Katsayı','Eğitim','P RGB','P renk','Q RGB','Q renk','Uçlar RGB','Uçlar renk'),list(laws),surfaces)}
<p>Son iki sütunun kapsadığı 48.960 adımda V3’ün üç kanalı 829 adımda, iki renk farkı 856 adımda sabit. Üç eğitim başarısının her birinde bu iki sınavda da yeni sıçrama var. Bunlar CPU tanıları. Hiçbiri tam hareket, ayrılmış NVIDIA bölgeleri ve fiziksel donanım doğrulamasından geçmedi.</p>"""

def chapter(data):
    energy=read('energy_glade')
    ex=read('glade_extra')
    med=ex['scenes']['prism/event/fp16_rgb8']
    scene=read('prism')
    rows={r['name']:r for r in data}
    lamp=read('gladelight')['report']
    age=read('gladeage')['cases']
    probe=read('gladeprobe')
    long=read('long_glade')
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
                           ('fern','stem','mae'),('ridge','cut','mae'),('canopy','actor_reveal','trail')]:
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
    names={tag:read(tag+'_glade')['names'] for tag in ('chase','glint','driftwall','fern','ridge','canopy')}
    tests=(('all','mae'),('all','temporal'),('all','rg'),('all','bg'),
           ('full_wrong','mae'),('reveal','trail'),('flat_trail','pair_error'),('final','mae'))
    titles=('RGB','Zaman','R−G','B−G','Yanlış rehber','İz','Ardıl fark','Sabit')
    def opened(n):
        j=scene['names'].index(n)
        for group in ('event','dark'):
            m=ex['scenes']['prism/'+group+'/fp16_rgb8']
            for t in range(3):yield f(m['reopen'+str(t)]['pair_error']['values'][j],5)
    stress=read('sprigscreen')
    labels={'İlk çözüm':'original','Common':'common/16','Minimum':'minimum/16','Local':'local/16',
            '14 terim':'base/14','12 terim':'base/12'}
    def screen(n):
        i=stress['names'].index(labels[n])
        for key in ('raw','colour','rgb'):
            for tag in ('P','Q','opposite'):yield f(stress['results'][tag][key]['over'][i],0)
    def signed(n):
        r=read('gladejac')['rows'][n]['all']
        for v in r['mean_signed']:yield f(v,4)
        yield f(r['above'][-1]-r['with_event'][1],0)
    return f"""<section id="ilkkare">
<div class="eyebrow">21. seri · İlk kare · 3,00</div>
<h2>Işık yandığında karakterin izi ne kadar kalıyor?</h2>
<p>Geçmişi kullanamadığımız bir noktada iki renk katkısından biri zayıfsa, ilk kareyi yeniden hesaplamak ışık geçişine yardımcı olabiliyor. Aynı karar düz duvardaki dalgalanmayı artırabiliyor. Ash ile Birch, Beech ile Maple aynı renk hesabını paylaşıyor. İlk kare düzeltmesi yalnız Birch ve Maple’da açık. Dört aday da elendi.</p>
<h3>Düz duvar, koyu doku ve renkli duvar</h3>
<p>İlk altı sütun yazılımsal Vulkan’da her yüzey için sırasıyla iz ve dalgalanma. Son iki sütun CPU’da çizginin rengi değişirken ve çizgi kaldırılırken V3 sabit kaldığı halde oluşan yeni renk adımları. Düşük değer daha iyi.</p>
{table('Yüzeyler ve çizgiler',('Düz iz','Dalga','Doku izi','Dalga','Duvar izi','Dalga','Renk','Boş'),BOTH,wall)}
<p>Beech düz duvarda sekiz koşulun tümünde izi azalttı. Dalgalanma beşinde arttı. İlk kare düzeltmesi her iki çiftin 18 ışık koşulu ortalamasını düşürdü. Son sütunlar V3’e göre en yüksek ışık hatası artışını ve görüldüğü koşulu veriyor.</p>
{table('Aydınlanma ve kararma',('İlk','İkinci','Üçüncü','Altı kare','Kayıp / 18','Artış','Koşul'),BOTH,glow)}
<h3>Prism · Birbirinden bağımsız karakter ve aydınlatma</h3>
<p>Aday seçiminden önce sabitlenen dört eş CPU akışı. Karakterin ve lambanın varlığı ayrı ayrı değişiyor. İki boyut, iki kare hızı, iki vekil ağ, iki başlangıç fazı ve iki hareket rehberiyle akış başına 32 koşul sınandı. Tablolar FP16’dan 8 bit renge dönüştürülen çıkışları gösteriyor.</p>
{table('Karakter ve lamba',titles,BOTH,panel(*tests))}
{table('V3’ten kötü koşul sayısı',titles,BOTH,panel(*tests,field='losses'))}
<p>Lamba açılırken karakterin geride bıraktığı aynı 216 nokta üç kare izlendi. Karakterli ve karaktersiz görüntüler arasındaki farktan iki hedefin farkı çıkarıldı. İlk üç sütun lamba açık, son üçü aynı noktalar lamba kapalıyken ölçüldü.</p>
{table('Açılan duvarda kalan fark',('Işık 1','Işık 2','Işık 3','Koyu 1','Koyu 2','Koyu 3'),BOTH,opened)}
{table('V3 sabitken yeni olaylar',('Alan','Duvar RGB','Duvar renk','Sabit RGB','Sabit renk'),BOTH,panel(('clear','new_area'),('clear','new_step'),('clear','new_colour'),('final','new_step'),('final','new_colour')))}
<details><summary>En kötü bölge, en kötü kare ve önceki altı sahne</summary>
<p>Her adayın V3’e göre en büyük artışı. Bölge 5 × 5 piksel, kare ve koordinatlar sıfırdan başlar. Bölge ile kare tepesinin yeri farklı olabilir.</p>
{table('En büyük RGB kaybı',('Bölge koşulu','Kare','Merkez','V3','Aday','Kare koşulu','Kare','V3','Aday'),NEW,worst)}
<p>Her değeri 32 koşul içindeki kayıp sayısı izliyor. Kısmi güven, saç parlaması, açılma izi, bitki sapı, sahne kesmesi ve karakter ardı ayrı ölçüldü.</p>
{table('Önceki sahneler',('Chase','Kayıp','Glint','Kayıp','Driftwall','Kayıp','Fern','Kayıp','Ridge','Kayıp','Canopy','Kayıp'),['V3','shield',*NEW],retained)}
{table('43.200 karelik sınavda kamera duruşu',('Doğru RGB','Kayıp','Zaman','Kayıp','Bozuk RGB','Kayıp','Zaman','Kayıp'),['V3','shield',*NEW],duration)}
</details>
<h3>NVIDIA karşılaştırması · Ayrılmış 288 bölge</h3>
<p>Aynı Witcher 3 sahnesinin üç görüntü stilinden sabit kareler. N1 ve N3 iki gerçek NVIDIA görüntüsüne, X girişe, Q ikinci geçişe uzaklık. Stil sütunları N3 hatasını, son sütun N3’te V3’ten daha uzak bölge sayısını gösteriyor. Hareketli NVIDIA karşılaştırması eksik.</p>
{table('Sabit kare',('N1','N3','X','Q','Standart','Doğal','Sinematik','Kayıp'),BOTH,target)}
<h3>Tek kodluk değişimin büyümesi</h3>
<p>İlk geçişte yalnız bir kanal bir kod değişti. V3’ün iki renk farkının sabit kaldığı 162.196 yönde bir koddan büyük yeni adımları saydık. Her hücre iki işlem sırasını ayırıyor. İkinci tabloda yalnız yeni yüzey göstergesi sıfırdan bire geçti. Tam güvende geçmiş geçerli ve geçersizken olanları ayırdık.</p>
{table('İlk geçişi değiştirme',('%100','%75','%50','%25','%0'),NEW,perturb)}
{table('Yeni yüzey işareti',('Geçerli','Geçersiz','%75','%50','%25','%0','Tepe'),NEW,flag)}
<p>İki çiftteki ortak hesap için sıçrama yönündeki ortalama katkılar. G zayıf geçişe verilen ağırlık, t geçişlerin renk farkı, Z ortak yönün payı ve W enerji dengesidir. Son sütun yalnız yuvarlama sonrasında eşiği geçen olayları sayıyor.</p>
{table('İşaretli katkılar',('G','t','Z','W','RGB sınırı','FP16','8 bit','Yuvarlamayla'),NEW[::2],signed)}
<h3>Sayısal doğrulama ve maliyet</h3>
<p>On bir girdi grubunda 45.098.880 kanal karşılaştırıldı. Ham hata sınırı 0,0001 kod. V3’ün statik maliyeti 10.754 matematik işlemi, 674 görüntü okuma, 131 yazma ve 15 bariyer. RX 9070 XT üzerinde gerçek FPS, gecikme ve kare süreleri ölçülmedi.</p>
{table('CPU ile yazılımsal Vulkan',('Tepe','Aşım','FP16','RGB8','Matematik','Okuma','Yazma','Bariyer'),NEW,parity)}
<h3>Sonraki deneyler · 22. seri hazırlığı</h3>
<p>İki geçici Vulkan denemesi ikinci ağda düz duvardaki 60 kare/sn yürüyüşte zamansal hatayı V3 düzeyinin altına indirdi. İlk ağda duvar kaybı sürdü. Işıkta Maple’ın Beech’e göre kazanımının koşula bağlı olarak %12,2–31,6’sı korundu.</p>
<p>İlk CPU çözümü üç stilde her iki NVIDIA eğitim hatasını düşürdü. Common, Minimum ve Local, son renk kodunu nasıl saklayacağını da hesaba katarak yeniden eğitildi. Son iki satırdaki daha kısa modeller eğitim şartlarını geçemedi. Bu tabloda bağımsız oyun veya ekran kartı sonucu bulunmuyor.</p>
{table('Tek kod değiştiğinde bir kodu aşan olaylar',('Ham P','Ham Q','Ham ters','Renk P','Renk Q','Renk ters','RGB P','RGB Q','RGB ters'),list(labels),screen)}
<p>P ve Q tek geçişin tek kanalında bir kod değişikliktir. Ters sütununda iki geçiş aynı kanalda zıt yönde değişir. Ham ve saklanan renk sütunları V3 renk farkları sabitken, son üç sütun V3’ün tüm kanalları sabitken ölçüldü. İki yöntemde üç renk sayısı da sıfır. Ham renk ve son RGB değerlerindeki olaylar sürdü. Bu yöntemler ana aday sayısına girmiyor.</p>
{early()}
</section>"""

def build():
    data=read('all')+sum((read(k+'_summary')[2:] for k in
                           ('joint','tonal','flow','band','nullspace','gap','spectrum','support','lock','grove','crown','glade')),[])
    assert len(data)==85 and list(read('glade_regressions'))==NEW and all(read('glade_regressions').values())
    body=chapter(data)+crown(data)+grove(data)+lock(data)+support(data)+diagnostics()+spectrum(data)+focus(data)+details()+view(data)+stage(data)+block(data,read('joint_extra'),read('tonal_extra'),read('energy_tonal'))
    page=render(data,read('extended'))
    a=page.index('Son seride Combined')
    b=page.index('Fiziksel ekran',a)
    page=page[:a]+('Beech düz koyu duvarda izi %30,6 azalttı. Dalgalanma %0,65 arttı. '
                    'Dört adayda da V3 sabitken yeni renk adımları görüldü. ')+page[b:]
    assert page.count('<section id="toplam"')==1
    return (page.replace('<section id="toplam"',body+'<section id="toplam"')
            .replace('Sade V4 · Odak araştırması','Sade V4 · İlk kare')
            .replace("let active=candidates.find(r=>r.name==='relief')","let active=candidates.find(r=>r.name==='beech')")
            .replace('Odak araştırması</small>','İlk kare</small>')
            .replace('<nav>','<nav><a href="#ilkkare">Son deneyler</a>')
            .replace('Son ikisi NumPy ile Vulkan arasındaki','Son ikisi aday başına 1.337.976 kanalda NumPy ile Vulkan arasındaki')
            .replace('yazılımsal Vulkan karesi','yazılımsal Vulkan karesi · CI'))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    Path(sys.argv[1]).write_text(build())
