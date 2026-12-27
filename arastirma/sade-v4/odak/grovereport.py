"""Offline view for the paired reconstruction and history experiment."""
import sys
from pathlib import Path
from summary import groups,read
from lockreport import chapter as lock,support,diagnostics,spectrum,table,render,focus,details,view,stage,block,f

NEW=groups['grove'][1].split()
BOTH=['V3','shield','galena','mica','jasper',*NEW]

def chapter(data):
    energy=read('energy_grove')
    ex=read('grove_extra')
    med=ex['scenes']['ridge/event/fp16_rgb8']
    drift=read('ridge')
    hair=read('glint_grove')
    chase=read('chase_grove')
    rows={r['name']:r for r in data}
    lamp=read('grovelight')['report']
    probe=read('groveprobe')
    long=read('long_grove')
    angles={'4 · 7,46':'four/7.46','4 · 7,38':'four/7.38','8 · 7,46':'all/7.46','8 · 7,38':'all/7.38'}
    def angle(label):
        a=read('tangentsolve')['results'][angles[label]][-1]
        values=a['measures']['projected']
        for col in zip(*values,strict=True):yield f((sum(v*v for v in col)/3)**.5,5)
        yield f(sum(a['reduced']['stored']),0)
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
        j=drift['names'].index(n)
        for mask,k in (('all','mae'),('all','temporal'),('smooth','mae'),('rough','mae'),
                      ('thin','mae'),('reveal','trail'),('final','mae'),('all','detail')):
            yield f(med[mask][k]['values'][j],4)
    def events(n):
        j=drift['names'].index(n)
        for k in ('new_moved_step','new_moved_colour'):yield f(med['aligned_motion'][k]['values'][j],0)
        for mask,k in (('all','mae'),('all','temporal'),('smooth','mae'),('reveal','trail'),('final','mae')):
            yield f(med[mask][k]['losses'][j],0)
    def cut(n):
        j=drift['names'].index(n)
        for zone in ('cut','cut1','cut2','partial_other'):
            for k in ('values','losses'):
                yield f(med[zone]['mae'][k][j],4 if k=='values' else 0)
    def repeat(n):
        for label,doc,tag in (('chase',chase,'partial'),('glint',hair,'glint_hair')):
            j=doc['names'].index(n)
            scene=ex['scenes'][label+'/event/fp16_rgb8']
            for mask,k in ((tag,'mae'),('reveal','trail'),('final','mae')):
                yield f(scene[mask][k]['values'][j],4)
            yield f(scene['final']['mae']['losses'][j],0)
    def worst(n):
        j=drift['names'].index(n)
        for kind in ('patch_growth','frame_growth'):
            _,a,b,c,t,x,y=drift['peaks']['fp16_rgb8']['all'][kind][j]
            yield list(drift['cases'])[c]
            yield str(t)
            if x>=0:yield str((x,y))
            yield f(a,4)
            yield f(b,4)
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
    assert drift['names']==BOTH
    return f"""<section id="tasima">
<div class="eyebrow">19. seri · Taşınan renk · 3,00</div>
<h2>Kamera kesmesinde renk daha hızlı toparlandı</h2>
<p>Willow’da kesme anındaki ortalama RGB hatası 7,98’den 5,58’e indi. Hareketle eşleştirilen merkezlerde 35 yeni renk adımı çıktı. Dört adayın tamamı geçiş koşullarını kaçırdı.</p>
<h3>Delikli metal, iki derinlik ve ani çekim değişimi</h3>
<p>Ridge işlemci sınavı 32 koşulda 470.400 merkez içeriyor. Genel RGB, zamansal fark, düz ve pürüzlü duvar, ince geometri, açılan yüzeyde iz, duruş ve kenar hataları. Düşük değer daha iyi. Çekim değişimi zamansal fark hesabından çıkarıldı. Ayrı bir tabloda doğrudan renk hatası ölçüldü.</p>
{table('Hareketli şerit',('RGB','Zaman','Düz','Pürüzlü','İnce','İz','Duruş','Kenar'),BOTH,moving)}
{table('Kesme ve yanlış yüzey',('Kesme','Kayıp','+1','Kayıp','+2','Kayıp','Kısmi yanlış','Kayıp'),BOTH,cut)}
<details open><summary>Yeni adımlar ve gerileyen koşullar</summary>
<p>İlk iki sütun giriş rengi hareketle eşleştirilince aynı kalan ve V3 farkı sıfır olan yerlerdeki yeni olay sayısını gösterir. Diğer sütunlarda V3’ten daha kötü sonuç alınan koşul sayıları var.</p>
{table('Yerel ve toplu kayıplar',('RGB adımı','Renk adımı','RGB / 32','Zaman / 32','Düz / 32','İz / 32','Duruş / 32'),BOTH,events)}
</details>
<details><summary>En çok bozulan 5 × 5 bölge ve kare</summary>
<p>V3’e göre hatası en çok artan alan ve kare ayrı ayrı aranır. Kare numarası sıfırdan başlar.</p>
{table('Yerel gerilemeler',('Alan koşulu','Kare','Merkez','V3','Aday','Kare koşulu','Kare','V3','Aday'),NEW,worst)}
</details>
<h2>İlk karedeki fark</h2>
<p>Ani ışık değişiminde ilk üç kareyi ve altı karelik ortalamayı yazılımsal Vulkan ile ölçtük. Altı kare ortalamasında Willow 15 geçişte iyileşti, üçünde geriledi. Son iki sütun V3’e göre en yüksek hata artışını ve koşulunu gösterir.</p>
{table('Işık geçişi',('İlk','İkinci','Üçüncü','Altı kare','Kayıp / 18','Artış','Koşul'),BOTH,glow)}
<h2>Bir kodluk değişim</h2>
<p>X ile Q sabitken yalnız P bir kod değişiyor. Hücrelerde iki faz ayrı. V3 karşılaştırmasında renk farkı değişmezken adayda bir kodu aşan adımlar sayıldı. Her faz ve güven düzeyi için 196.608 yapay giriş var. Bu sayılar oyundaki sıklığı göstermez.</p>
{table('Kısmi güven ve renk',('%100','%75','%50','%25','%0'),probe['names'],perturb)}
<h2>NVIDIA karşılaştırması</h2>
<p>Witcher 3’ün tek sahnesinde eğitimden ayrılan 288 bölge. N1 ve N3 birbirinden farklı iki NVIDIA görüntüsüne RMS uzaklıktır. X ve Q, sırasıyla giriş ve ikinci geçişe uzaklığı ölçer. Son sütunda N3 hatası artan bölgeler var. Aynı eğitim bütçesinde Reed ve Willow sekiz, Larch ve Alder on altı parlaklık terimi kullanıyor.</p>
{table('Üç stil',('N1','N3','X','Q','Standard N3','Natural N3','Cinematic N3','Kayıp / 288'),['V3','helium','galena','mica','jasper',*NEW],target)}
<details><summary>Önceki sahneler ve 43.200 karelik kamera testi</summary>
<p>İki ayrı işlemci sahnesinde önce delikli yüzey, sonra saç ve parlama sonuçları var. Her grupta son sütun duruşta gerileyen koşul sayısıdır. Alttaki uzun dizide doğru ve bozulmuş hareket vektörleri ayrı gösterilir.</p>
{table('Önceki iki sahne',('Kısmi','İz','Duruş','Kayıp','Saç','İz','Duruş','Kayıp'),['V3','shield','galena',*NEW],repeat)}
{table('Uzun duruş',('Doğru RGB','Kayıp','Zaman','Kayıp','Bozuk RGB','Kayıp','Zaman','Kayıp'),['V3','shield',*NEW],duration)}
</details>
<details><summary>Dokuz sayısal sınav ve statik maliyet</summary>
<p>Aday başına 9.284.064 kanal. Larch’ta bir FP16 farkı bulundu. Saklanan RGB8 kodları aynı kaldı. V3’te 10.754 aritmetik komut, 674 okuma, 131 yazma ve 15 bariyer var. Gerçek GPU performansı ölçülmedi.</p>
{table('Sayısal farklar',('Tepe','İhlal','FP16','RGB8','Aritmetik','Okuma','Yazma','Bariyer'),NEW,parity)}
</details>
<h2>20. serinin ön elemesi</h2>
<p>Giriş rengini değişim büyüklüğüne göre taşıyan 24 eğitim çözümünü taradık. Dört grup birincisi de 1.119.744 örneğin bir milyondan fazlasında sürekli renk farkının büyüklüğünü düşürdü. Önceden doğru renkleri de bozdukları için bu çözümleri eledik. Bu işlemci deneyi Vulkan puanlarına dahil edilmedi.</p>
<h3>Renk farkını küçültmeden yönünü değiştirme</h3>
<p>96 eğitim bölgesi üzerinde dört ve sekiz renk terimiyle iki ayrı N1 sınırı denendi. İlk dört sütun geçerli sürekli RGB çıkışındaki RMS uzaklıklar. V3 aynı eğitim bölgelerinde N3 için 3,8852 verdi. Dört çözüm de bunun gerisinde kaldı. Son sütun, FP16 ve RGB8 yuvarlamalarından sonra Q’ya göre renk farkı uzunluğu azalan pikselleri sayar.</p>
{table('Eğitim · 1.119.744 piksel',('N1','X','Q','N3','Azalan'),list(angles),angle)}
<h3>Parlamanın üçüncü karesi</h3>
<p>İki yerel Vulkan ağında altı parlama koşulunda, erken dönüş sırasında devreye giren düzeltmeyi ayırınca Larch’ın üçüncü kare hatası 0,24027’den sıfıra indi. Aynı değişiklik düz koyu duvarın dört koşuluna etki etmedi. Işıkta ilk altı karenin ortalaması 18 koşulun 10’unda hâlâ V3’ün gerisinde.</p>
<p><strong>Ayrı tanı.</strong> Yerel ve GitHub kontrollerinde 192 satırın 57’si birebir eşleşmedi. Yerel sayılar aday puanlarına veya üstteki CI kare sayısına eklenmedi.</p>
</section>"""

def build():
    data=read('all')+sum((read(k+'_summary')[2:] for k in
                           ('joint','tonal','flow','band','nullspace','gap','spectrum','support','lock','grove')),[])
    assert len(data)==77 and list(read('grove_regressions'))==NEW and all(read('grove_regressions').values())
    body=chapter(data)+lock(data)+support(data)+diagnostics()+spectrum(data)+focus(data)+details()+view(data)+stage(data)+block(data,read('joint_extra'),read('tonal_extra'),read('energy_tonal'))
    page=render(data,read('extended'))
    a=page.index('Son seride Combined')
    b=page.index('Fiziksel ekran',a)
    page=page[:a]+('Willow’da ani ışık hatası 0,7145’ten 0,3928’e indi. '
                    'Düz koyu duvardaki dalgalanma sekiz koşulda arttı. İnce çizgilerde 62 yeni renk adımı var. ')+page[b:]
    assert page.count('<section id="toplam"')==1
    return (page.replace('<section id="toplam"',body+'<section id="toplam"')
            .replace('Sade V4 · Odak araştırması','Sade V4 · Taşınan renk')
            .replace("let active=candidates.find(r=>r.name==='relief')","let active=candidates.find(r=>r.name==='willow')")
            .replace('Odak araştırması</small>','Taşınan renk</small>')
            .replace('<nav>','<nav><a href="#tasima">Son deneyler</a>')
            .replace('Son ikisi NumPy ile Vulkan arasındaki','Son ikisi aday başına 1.337.976 kanalda NumPy ile Vulkan arasındaki')
            .replace('yazılımsal Vulkan karesi','yazılımsal Vulkan karesi · CI'))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    Path(sys.argv[1]).write_text(build())
