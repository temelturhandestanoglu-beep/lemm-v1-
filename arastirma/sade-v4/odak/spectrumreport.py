"""Offline paired comparison with operator-specific limits and disjoint sources."""
import sys
from pathlib import Path
from summary import groups,read
from gapreport import table,render,focus,details,view,stage,block,f

NEW=groups['spectrum'][1].split()
BOTH=['V3','shield','galena',*NEW]
def chapter(data):
    energy=read('energy_spectrum')
    ex=read('spectrum_extra')
    med=ex['scenes']['chase/event/fp16_rgb8']
    gl=ex['scenes']['glint/event/fp16_rgb8']
    chase=read('chase')
    hair=read('glint_spectrum')
    rows={r['name']:r for r in data}
    lamp=read('spectrumlight')['report']
    quant=read('spectrumround')
    long=read('long_spectrum')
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
    def moving(n):
        j=chase['names'].index(n)
        for mask,k in (('all','mae'),('missing','mae'),('partial','mae'),('full','mae'),
                      ('reveal','trail'),('reveal','pair_error'),('final','mae'),('all','detail')):
            yield f(med[mask][k]['values'][j],4)
    def glint(n):
        j=hair['names'].index(n)
        for mask,k in (('all','mae'),('all','temporal'),('glint_hair','mae'),('reveal','trail'),('final','mae')):
            yield f(gl[mask][k]['values'][j],4)
            yield f(gl[mask][k]['losses'][j],0)
    def worst(n):
        j=chase['names'].index(n)
        for kind in ('patch_growth','frame_growth'):
            _,a,b,c,t,x,y=chase['peaks']['fp16_rgb8']['all'][kind][j]
            yield list(chase['cases'])[c]
            yield str(t)
            if x>=0:yield str((x,y))
            yield f(a,4)
            yield f(b,4)
    def roundings(n):
        j=quant['names'].index(n)
        for key in ('hue','empty'):
            a=quant['results'][key]
            for k in ('direct','display'):yield f(a['totals'][k][j],0)
            for k in ('changed_by_fp16','avoided_by_fp16'):yield f(a[k][j],0)
        yield f(rows[n]['transferHue'],0)
    def duration(n):
        j=long['names'].index(n)
        for k in ('exact/stop','degraded/stop'):
            for label in ('rgb','temporal'):
                entry=long['groups'][k][label]
                yield f(entry['mean'][j],4)
                yield f(entry['worse'][j],0)
    def parity(n):
        a=ex['parity'][n]['expanded']
        yield f(a['max_rgb8'],8)
        for k in ('over_limit','fp16_changed','rgb8_changed'):yield f(a[k],0)
        for k in ('math','reads','writes','barriers'):yield f(rows[n][k],0)
    assert chase['names']==BOTH
    return f"""<section id="kontrast">
<div class="eyebrow">16. seri · Kanal kontrastı · 3,00</div>
<h2>Hangi kazanım hangi sahnede kayboldu?</h2>
<p>Dört adayın her biri en az bir görüntü sınavında geriledi. Yeni hesap, kayıp katkıyı önce tamamlayıp renk düzeltmesini bir kez yapıyor. Iris ve Topaz ayrıca hareket düzeltmesini üç kanalda aynı anda uygulanabilecek aralıkla sınırlıyor.</p>
<h2>NVIDIA karşılaştırması</h2>
<p>Tek Witcher 3 sahnesi, üç stil, eğitimden ayrılan 288 bölge. N1 ve N3 iki ayrı NVIDIA görüntüsüne RMS uzaklık. X ve Q girişe ve ikinci geçişe uzaklık olup etkiyi izliyor. Son sütun N3 hatasının V3’ü aştığı bölge sayısı.</p>
{table('Ayrılan bölgeler',('N1','N3','X','Q','Standard N3','Natural N3','Cinematic N3','Kayıp / 288'),['V3','helium','galena',*NEW],target)}
<h2>Gölge ve delikli yüzey</h2>
<p>32 yeni işlemci koşulu. İlk dört sütun RGB mutlak hata ortalaması. Açılma izi nesneli ve nesnesiz çıkışları karşılaştırır. Sonraki sütun iki hedef arasındaki doğal farkı çıkarır. Son duruşta dört yöntemin RGB hatası da 32 koşulun tamamında arttı.</p>
{table('Kısmi güven',('Tümü','Eksik','Kısmi','Tam','Açılma izi','Hata farkı','Duruş','Kenar'),BOTH,moving)}
<details open><summary>En çok bozulan 5 × 5 bölge ve kare</summary>
<p>Her satırda iki ayrı arama var. V3’e göre RMS hatası en çok artan alan ve en çok artan kare ayrı gösterilir. Kare dizinleri sıfırdan başlar.</p>
{table('En büyük yerel gerilemeler',('Alan koşulu','Kare','Merkez','V3','Aday','Kare koşulu','Kare','V3','Aday'),NEW,worst)}
</details>
<h2>Işık ve gölge geçişleri</h2>
<p>Yazılımsal Vulkan ile 18 koşul. Olaydan sonraki ilk üç kare ve altı karelik ortalama. Son iki sütunda altı karede V3’e göre en büyük hata artışı ve görüldüğü durum var.</p>
{table('Işık',('İlk','İkinci','Üçüncü','Altı kare','Kayıp / 18','Fark','Koşul'),BOTH,glow)}
<details open><summary>Renk adımlarında FP16 etkisi</summary>
<p>Her iki yolda da özgün FP16 ve RGB8 kontrolünün sabit olduğu yerler sayıldı. Her dörtlüde doğrudan RGB8, gerçek sıra, FP16 ile oluşan ve kaybolan olaylar var. Sol grup iki çizgi rengini, sağ grup çizgi ve boş duvarı karşılaştırır. Son sütun 2.304 koşuldaki renk sayısıdır.</p>
{table('Aynı kontrol maskesi',('RGB8','FP16→8','Ek','Giden','RGB8','FP16→8','Ek','Giden','Geniş'),quant['names'],roundings)}
</details>
<details><summary>Saç, ışık ve duruş</summary>
<p>Her ölçünün ardından V3’ün gerisinde kalınan koşul sayısı verilir. Önceki serinin 32 sahnesi eşlenerek tekrarlandı.</p>
{table('Saç',('RGB','Kayıp','Zaman','Kayıp','Saç','Kayıp','İz','Kayıp','Duruş','Kayıp'),BOTH,glint)}
{table('Uzun duruş',('Doğru RGB','Kayıp','Zaman','Kayıp','Bozuk RGB','Kayıp','Zaman','Kayıp'),['V3','shield',*NEW],duration)}
</details>
<details><summary>Altı sayısal sınav ve statik maliyet</summary>
<p>Aday başına 6.728.160 kanal. Grup içi renk hesabı doğrulandı. V3’te 10.754 aritmetik komut, 674 okuma, 131 yazma ve 15 bariyer var. Bu sayılardan gerçek GPU kare süresi çıkarılamaz.</p>
{table('Sayısal farklar',('Tepe','İhlal','FP16','RGB8','Aritmetik','Okuma','Yazma','Bariyer'),NEW,parity)}
</details></section>"""

def build():
    data=read('all')+sum((read(k+'_summary')[2:] for k in
                           ('joint','tonal','flow','band','nullspace','gap','spectrum')),[])
    assert len(data)==65 and list(read('spectrum_regressions'))==NEW and all(read('spectrum_regressions').values())
    body=chapter(data)+focus(data)+details()+view(data)+stage(data)+block(data,read('joint_extra'),read('tonal_extra'),read('energy_tonal'))
    page=render(data,read('extended'))
    a=page.index('Son seride Combined')
    b=page.index('Fiziksel ekran',a)
    page=page[:a]+('Iris, Prizm’in 266 yeni renk adımını 70’e indirdi. V3 bu ölçümde sıfır verdi. '
                    'Dört yeni yöntemin de N3 hatası V3’ü aştı. ')+page[b:]
    assert page.count('<section id="toplam"')==1
    return (page.replace('<section id="toplam"',body+'<section id="toplam"')
            .replace('Sade V4 · Odak araştırması','Sade V4 · Kanal kontrastı')
            .replace("let active=candidates.find(r=>r.name==='relief')","let active=candidates.find(r=>r.name==='iris')")
            .replace('Odak araştırması</small>','Kanal kontrastı</small>')
            .replace('<nav>','<nav><a href="#kontrast">Son deneyler</a>')
            .replace('Son ikisi NumPy ile Vulkan arasındaki','Son ikisi aday başına 1.337.976 kanalda NumPy ile Vulkan arasındaki')
            .replace('yazılımsal Vulkan karesi','yazılımsal Vulkan karesi · CI'))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    Path(sys.argv[1]).write_text(build())
