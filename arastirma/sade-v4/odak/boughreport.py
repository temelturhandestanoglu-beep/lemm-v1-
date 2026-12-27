"""Read-only, offline 3.00 comparison. Keep earlier experiments accessible in the same view."""
import sys
from pathlib import Path
from summary import groups,read
from gladereport import chapter as glade,crown,grove,lock,support,diagnostics,spectrum,table,render,focus,details,view,stage,block,f

NEW=groups['bough'][1].split()
BOTH=['V3','shield','ash','beech',*NEW]

def chapter(data):
    energy=read('energy_bough')
    ex=read('bough_extra')
    med=ex['scenes']['latticewall/event/fp16_rgb8']
    scene=read('latticewall')
    rows={r['name']:r for r in data}
    lamp={**read('gladelight')['report'],**read('boughlight')['report']}
    age=read('boughage')['cases']
    probe=read('boughprobe')
    long=read('long_bough')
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
                           ('fern','stem','mae'),('ridge','cut','mae'),('canopy','actor_reveal','trail'),('prism','reveal','trail')]:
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
    names={tag:read(tag+'_bough')['names'] for tag in ('chase','glint','driftwall','fern','ridge','canopy','prism')}
    def channel(n):
        k='short' if n=='hazel'else 'broad'
        for pair in read('boughjac')['rows'].values():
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
    local=read('surface_bough')['records']
    tests=(('all','mae'),('all','temporal'),('all','rg'),('all','bg'),
           ('full_wrong','mae'),('halt1','mae'),('restart','mae'),('halt2','mae'),('final','mae'))
    titles=('RGB','Zaman','R−G','B−G','Yanlış rehber','Fren 1','Hareket','Fren 2','Sabit')
    def region(n):
        j=scene['names'].index(n)
        p=scene['peaks']['fp16_rgb8']['all']
        for kind in ('pixel_growth','patch_growth','frame_growth'):
            up,a,b,c,t,x,y=p[kind][j]
            yield list(scene['cases'])[c]
            yield str(t)
            if kind!='frame_growth':yield str((x,y))
            yield f(up,4)
    def calibration(n):
        t=train['trials'][n]
        yield str(len(t))
        yield f(t[-1]['failed'],0)
        for tag in ('P','Q','opposite'):
            r=train['screen'][tag][n]
            for phase in ('ideal','byte'):yield f(r[phase]['over'],0)
    train=read('shiftband')
    camera=read('bough_motion')['scores']['pan']
    def pan(n):
        for k in ('temporal','during','stop'):
            yield f(camera[n][k]['avg'],5)
            yield f(camera[n][k]['V3']['worse'],0)
    st=read('regiontail')['trials']
    def regional(n):
        r=st[n][-1]
        v=r['metrics']['stored']
        yield f(r['miss'],0)
        for k in ('tail','worst'):yield f(v[k],5)
        for k in v['lost']:yield f(k,0)
        yield f(v['colour_loss'],0)
    signals=dict(V3='V3',Aspen='aspen',Rowan='rowan',Merkez='centre',**{'Beş nokta':'coherent'})
    compiled=read('lightcoherence')['records']
    def gate(n):
        for net in ('base','alt'):
            for condition in ('flat/walk30','flat/walk60','dark/walk30','dark/rise'):
                r=compiled[net+'/'+condition]
                yield f((sum(r['scores'][signals[n]]['all']['movement'])/(15*r['n']))**.5,5)
    return f"""<section id="ciftgecis">
<div class="eyebrow">22. seri · Çift geçiş · 3,00</div>
<h2>Karakter geçtikten sonra duvar eski rengine dönüyor mu?</h2>
<p>Henüz her koşulda dönmüyor. Aspen koyu dokuda her iki ölçümü de iyileştirdi. Düz yüzeyde sekiz koşulun dördünde, renkli duvarda yedisinde dalgalanma arttı. Dört aday da elendi. V3 kullanımda kalıyor.</p>
<h3>Yazılımsal Vulkan · İki ağ</h3>
<p>Hazel ve Holly 12 terimli, Aspen ve Rowan 22 terimli bir parlaklık hesabı kullanıyor. İki yöntemde de altı parçalı renk eğrisi var. Holly ve Rowan geçmiş geçersizken eksik katkıyı ayrıca düzeltiyor. Her çiftteki fark bu işlemin etkisini gösteriyor.</p>
{table('Yüzeyler ve çizgiler',('Düz iz','Dalga','Doku izi','Dalga','Duvar izi','Dalga','Renk','Boş'),BOTH,wall)}
<p>İlk altı sütun iz ve dalgalanmayı RGB8 kodunda gösteriyor. Son iki sütun CPU’da ince çizginin rengi değişirken ve çizgi kaldırılırken V3’ün renk farklarını sabit tuttuğu adımlardaki yeni sıçramalar. Sınır bir kod.</p>
{table('Altı karede ışık hatası',('İlk','İkinci','Üçüncü','Ortalama','Kayıp / 18','En büyük artış','Koşul'),BOTH,glow)}
<p>Rowan ışık geçişinde en düşük ortalamayı verdi. Koyu yüzeyde beş karelik parlama sonrasında V3’ten daha büyük hata üretti.</p>
<details><summary>İki hızda düz duvar ve düzeltmenin kapanışı</summary>
<p>1.344 karelik yerel Vulkan tekrarında iki ağ ve dört senaryo kullanıldı. Tabloda düz duvarın iki hızı var. Her sütun çiftinde altı yaşın ortalama mutlak izi ve ardışık beş hata farkının RMS değeri gösteriliyor. Bu iki tanım üstteki sekiz koşullu ortalamadan ayrı.</p>
{table('Yerel duvar ölçümü',('İlk 30','RMS','İlk 60','RMS','İkinci 30','RMS','İkinci 60','RMS'),['V3','beech',*NEW],walls)}
<p>İkinci ağda 60 kare/sn hızında Rowan’ın Aspen’e göre ek 15.202 kod² hatasının 9.834’ü düzeltmenin kapanışında oluştu. Aynı ağın aydınlanma denemesinde işlem toplam hatayı 230.227 kod² düşürdü.</p>
<p>Sonraki iki tanıda yalnız ek düzeltmenin çalışacağı yeri belirleyen işaret değişti. Merkez, girişteki renk değişiminin boyunu kullanıyor. Beş nokta, dört köşenin değişim yönünü de karşılaştırıyor. Aşağıdaki değerlerin tamamı yerel zamansal RMS ölçümüdür.</p>
{table('Işık ile açılmayı ayırma',('İlk 30','İlk 60','Doku','Işık','İkinci 30','İkinci 60','Doku','Işık'),list(signals),gate)}
<p>Beş nokta ikinci ağda iki düz duvarın dalgalanmasını V3’ün altına indirdi. 30 kare/sn hızında doğrudan iz 0,08429 ile V3’ün 0,07636 değerinin üzerinde. İlk ağda iki hızda da dalgalanma sorunu sürüyor.</p>
</details>
<h3>Bağımsız sınav · Çit, karakter ve iki fren</h3>
<p>Yeni CPU sınavında 32 koşul ve üç eş akış var. Çit ve karakter tek tek kaldırıldı. Geometriler ve hareketler aday seçilmeden önce sabitlendi. Bu benzetim gösterim hesabını sınar. Vulkan’daki ek duvar düzeltmesi burada yok.</p>
{table('Yeni sahne',titles,BOTH,panel(*tests))}
{table('V3’ten kötü koşul sayısı',titles,BOTH,panel(*tests,field='losses'))}
<p>İz, nesne varken ve yokken aynı yerde ölçülen farktır. Hata sütununda iki hedefin aynı konumdaki farkı da çıkarıldı. Bunlar ayrı ölçülerdir. Sabit bölümde dört adayın da RGB hatası her koşulda arttı.</p>
{table('Duvar ve kalan iz',('Karakter izi','Hata','Çit izi','Hata','Sabit RGB adımı','Sabit renk adımı'),BOTH,panel(('clear','actor_trail'),('clear','actor_pair_error'),('clear','fence_trail'),('clear','fence_pair_error'),('final','new_step'),('final','new_colour')))}
<details><summary>En kötü piksel, bölge, kare ve önceki yedi sahne</summary>
<p>V3’e göre en büyük hata artışı ve bulunduğu yer. Kare ve merkez koordinatları sıfırdan başlar. Bölge 5 × 5 pikseldir.</p>
{table('Tepe artışlar',('Piksel koşulu','Kare','Merkez','Artış','Bölge koşulu','Kare','Merkez','Artış','Kare koşulu','Kare','Artış'),NEW,region)}
<p>Önceki sahnelerde her değerden sonra V3’e göre kayıp görülen koşul sayısı verildi. Toplam 32 koşul var.</p>
{table('Önceki sahneler',tuple(k for n in ('Chase','Glint','Driftwall','Fern','Ridge','Canopy','Prism')for k in (n,'Kayıp')),['V3','shield',*NEW],retained)}
{table('Yazılımsal Vulkan · Kamera hareketi ve duruşu',('Zaman','Kayıp / 12','Hareket','Kayıp / 12','Duruş','Kayıp / 12'),BOTH,pan)}
{table('43.200 karede kamera duruşu',('Doğru RGB','Kayıp','Zaman','Kayıp','Bozuk RGB','Kayıp','Zaman','Kayıp'),['V3','shield',*NEW],duration)}
</details>
<h3>Gerçek NVIDIA görüntüleri · Ayrılmış 288 bölge</h3>
<p>Aynı Witcher 3 sahnesindeki üç stil ve iki NVIDIA referansı. X girişe, Q ikinci geçişe uzaklık. Stil sütunları N3 hatasını, son sütun bu hatanın V3’ü aştığı bölge sayısını gösteriyor. Hareketli referans ölçülmedi.</p>
{table('Sabit kare',('N1','N3','X','Q','Standart','Doğal','Sinematik','Kayıp'),BOTH,target)}
<details><summary>Eğitimde en yüksek bölge hatalarının denetlenmesi</summary>
<p>Ayrılmış görüntüler kullanılmadı. Tek eksenli (single) ve iki eksenli (fork) renk hesabında bölgesel kayba dört farklı ağırlık verildi. Üç stildeki 96 bölgenin iki hedefi için, V3 üzerindeki kare hata artışı V3’ün kare hatası artı bire bölündü. En kötü 24 değerin ortalaması ve tek en kötü sonuç gösteriliyor. Son sütun Q zaten N3’e eşitken renk farklarının küçüldüğü piksel sayısı.</p>
{table('Bölgesel kayıp',('İhlal / 105','En kötü 24','Tepe','N1 kayıp','N3 kayıp','Renk kaybı'),list(st),regional)}
</details>
<h3>Yerel renk sıçramaları</h3>
<p>P birinci, Q ikinci geçiş. Ters harekette aynı kanal iki girişte zıt yönde bir kod oynuyor. Her üçlüde ilk değer, V3 renk farkları sabitken yeni renk adımı. İkinci ve üçüncü değerler, V3 RGB sabitken gerçek çıkışta ve kuramsal ortak yuvarlamada bir kodu aşan RGB adımları. Kuramsal hesapta kutu ve FP16 uygulanmadı.</p>
{table('Tek kanal ve ortak parlaklık',('P renk','RGB','Ortak','Q renk','RGB','Ortak','Ters renk','RGB','Ortak'),NEW[::2],channel)}
<details><summary>Hareket güveni ve sonraki parlaklık deneyi</summary>
<p>Hücrelerde iki faz ayrı veriliyor. Üst tabloda P değişirken geçmişin güveni, alt tabloda tüm renk girdileri sabitken yalnız yüzeyin açılma işareti değişti. Son sütundaki tepe RGB8 kodudur.</p>
{table('Geçmişe güven',('%100','%75','%50','%25','%0'),NEW,perturb)}
{table('Yeni yüzey işareti',('Geçerli','Geçersiz','%75','%50','%25','%0','Tepe'),NEW,flag)}
<p>Sonraki CPU deneyi ortak parlaklık adımına yön sınırı ekledi. İlk sütunda terim sayısı ve ceza ağırlığı var. Her harekette 24.576 bağımsız sentetik adım, V3 süzgeci olmadan ölçüldü. Ortak hedef ile kutu ve FP16 sonrasındaki RGB8 sonucu ayrı sayıldı. Sıfır ihlal için eğitimde 105 koşulun tamamı sağlanmalı.</p>
{table('Yön sınırı',('Tur','İhlal','P hedef','RGB8','Q hedef','RGB8','Ters hedef','RGB8'),list(train['trials']),calibration)}
</details>
<h3>Sayısal doğrulama ve maliyet</h3>
<p>Her adayda 12 giriş grubunda 12.227.280 kanal karşılaştırıldı. Ham fark sınırı 0,0001 kod. V3’ün statik maliyeti 10.754 matematik işlemi, 674 okuma, 131 yazma ve 15 bariyer. Bu sayım fiziksel GPU süresini veya gecikmeyi ölçmüyor.</p>
{table('CPU ve yazılımsal Vulkan',('Tepe','Aşım','FP16','RGB8','Matematik','Okuma','Yazma','Bariyer'),NEW,parity)}
</section>"""

def build():
    data=read('all')+sum((read(k+'_summary')[2:] for k in
                           ('joint','tonal','flow','band','nullspace','gap','spectrum','support','lock','grove','crown','glade','bough')),[])
    assert len(data)==89 and list(read('bough_regressions'))==NEW and all(read('bough_regressions').values())
    body=chapter(data)+glade(data)+crown(data)+grove(data)+lock(data)+support(data)+diagnostics()+spectrum(data)+focus(data)+details()+view(data)+stage(data)+block(data,read('joint_extra'),read('tonal_extra'),read('energy_tonal'))
    page=render(data,read('extended'))
    a=page.index('Son seride Combined')
    b=page.index('Fiziksel ekran',a)
    page=page[:a]+('Aspen koyu dokuda izi %42,7 ve dalgalanmayı %5,1 azalttı. Düz duvarda dalgalanma %13,2 arttı. '
                    'Dört adayda da V3 sabitken yeni renk adımları görüldü. ')+page[b:]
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
    page=page.replace('</style>',local_style+'</style>',1)
    return (page.replace('<section id="toplam"',body+'<section id="toplam"')
            .replace('Sade V4 · Odak araştırması','Sade V4 · Çift geçiş')
            .replace("let active=candidates.find(r=>r.name==='relief')","let active=candidates.find(r=>r.name==='aspen')")
            .replace('Odak araştırması</small>','Çift geçiş</small>')
            .replace('<nav>','<nav><a href="#ciftgecis">Son deneyler</a>')
            .replace('Son ikisi NumPy ile Vulkan arasındaki','Son ikisi aday başına 1.337.976 kanalda NumPy ile Vulkan arasındaki')
            .replace('yazılımsal Vulkan karesi','yazılımsal Vulkan karesi · CI'))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    Path(sys.argv[1]).write_text(build())
