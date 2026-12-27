"""Offline view for the paired reconstruction and history experiment."""
import sys
from pathlib import Path
from summary import groups,read
from spectrumreport import chapter as spectrum,table,render,focus,details,view,stage,block,f

NEW=groups['support'][1].split()
BOTH=['V3','shield','galena','iris',*NEW]

def chapter(data):
    energy=read('energy_support')
    ex=read('support_extra')
    med=ex['scenes']['driftwall/event/fp16_rgb8']
    drift=read('driftwall')
    hair=read('glint_support')
    chase=read('chase_support')
    rows={r['name']:r for r in data}
    lamp=read('supportlight')['report']
    probe=read('supportprobe')
    long=read('long_support')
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
        for mask,k in (('all','mae'),('all','temporal'),('same','mae'),('wrong','mae'),
                      ('wrong_wall','mae'),('reveal','trail'),('final','mae'),('all','detail')):
            yield f(med[mask][k]['values'][j],4)
    def events(n):
        j=drift['names'].index(n)
        for k in ('new_step','new_colour'):yield f(med['clear'][k]['values'][j],0)
        for mask,k in (('all','mae'),('all','temporal'),('wrong','mae'),('reveal','trail'),('final','mae')):
            yield f(med[mask][k]['losses'][j],0)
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
        a=ex['parity'][n]['combined']
        yield f(a['max_rgb8'],8)
        for k in ('over_limit','fp16_changed','rgb8_changed'):yield f(a[k],0)
        for k in ('math','reads','writes','barriers'):yield f(rows[n][k],0)
    assert drift['names']==BOTH
    return f"""<section id="destek">
<div class="eyebrow">17. seri · Karşı katkı · 3,00</div>
<h2>Hareket düzeldi, duruşta hata kaldı</h2>
<p>Koyu duvar önündeki dokuz telli kasnak dönerken ışık ve gölge değişiyor. Hareket durunca dört yöntemin de RGB hatası 32 koşulun 31’inde V3’ü aştı. Aşağıdaki işlemci sınavı ilk dört ısınma karesinden sonra 479.600 merkezi ölçüyor. Kısmi güvenli merkezlerin 52.024’ünde geçmişe farklı bir yüzey karıştı.</p>
{table('Hareketli kasnak',('RGB','Zaman','Aynı yüzey','Karışma','Duvarda karışma','Açılma izi','Duruş','Kenar'),BOTH,moving)}
<details open><summary>Yeni adımlar ve gerileyen koşullar</summary>
<p>İlk iki sütun açık duvardaki yeni olay sayısıdır. Diğer sütunlar V3’ten daha kötü sonuç alınan koşul sayısını gösterir.</p>
{table('Yerel ve toplu kayıplar',('RGB adımı','Renk adımı','RGB / 32','Zaman / 32','Karışma / 32','İz / 32','Duruş / 32'),BOTH,events)}
</details>
<details><summary>En çok bozulan 5 × 5 bölge ve kare</summary>
<p>V3’e göre hatası en çok artan alan ve kare ayrı ayrı aranır. Kare numarası sıfırdan başlar.</p>
{table('Yerel gerilemeler',('Alan koşulu','Kare','Merkez','V3','Aday','Kare koşulu','Kare','V3','Aday'),NEW,worst)}
</details>
<h2>İlk karedeki fark</h2>
<p>Ani ışık değişiminde ilk üç kareyi ve altı karelik ortalamayı yazılımsal Vulkan ile ölçtük. Dört yöntem ikinci kareden altıncıya kadar aynı sonucu verdi. Son iki sütun V3’e göre en yüksek hata artışını ve koşulunu gösterir.</p>
{table('Işık geçişi',('İlk','İkinci','Üçüncü','Altı kare','Kayıp / 18','Artış','Koşul'),BOTH,glow)}
<h2>Bir kodluk değişim</h2>
<p>X ile Q sabitken yalnız P bir kod değişiyor. Hücrelerde iki faz ayrı. V3 karşılaştırmasında renk farkı değişmezken adayda bir kodu aşan adımlar sayıldı. Her faz ve güven düzeyi için 196.608 yapay giriş var. Bu sayılar oyundaki sıklığı göstermez.</p>
{table('Kısmi güven ve renk',('%100','%75','%50','%25','%0'),probe['names'],perturb)}
<h2>NVIDIA karşılaştırması</h2>
<p>Witcher 3’ün tek sahnesinde eğitimden ayrılan 288 bölge. N1 ve N3 birbirinden farklı iki NVIDIA görüntüsüne RMS uzaklıktır. X ve Q, sırasıyla giriş ve ikinci geçişe uzaklığı ölçer. Son sütunda N3 hatası artan bölgeler var. Tam geçmişte dört yeni yöntem aynı sabit görüntüyü verdi.</p>
{table('Üç stil',('N1','N3','X','Q','Standard N3','Natural N3','Cinematic N3','Kayıp / 288'),['V3','helium','galena','iris',*NEW],target)}
<details><summary>Önceki sahneler ve 43.200 karelik kamera testi</summary>
<p>İki ayrı işlemci sahnesinde önce delikli yüzey, sonra saç ve parlama sonuçları var. Her grupta son sütun duruşta gerileyen koşul sayısıdır. Alttaki uzun dizide doğru ve bozulmuş hareket vektörleri ayrı gösterilir.</p>
{table('Önceki iki sahne',('Kısmi','İz','Duruş','Kayıp','Saç','İz','Duruş','Kayıp'),['V3','shield','galena',*NEW],repeat)}
{table('Uzun duruş',('Doğru RGB','Kayıp','Zaman','Kayıp','Bozuk RGB','Kayıp','Zaman','Kayıp'),['V3','shield',*NEW],duration)}
</details>
<details><summary>Yedi sayısal sınav ve statik maliyet</summary>
<p>Aday başına 7.514.592 kanal. Cairn’de tek FP16 ayrımı RGB8’de aynı koda yuvarlandı. V3’te 10.754 aritmetik komut, 674 okuma, 131 yazma ve 15 bariyer var. Gerçek GPU performansı ölçülmedi.</p>
{table('Sayısal farklar',('Tepe','İhlal','FP16','RGB8','Aritmetik','Okuma','Yazma','Bariyer'),NEW,parity)}
</details></section>"""

def diagnostics():
    doc=read('quantguard')
    energy=read('quantenergy')['summary']
    scores=read('confidence')['scores']
    labels={'Mica':'mica','Yalnız FP16 payı':'bin','Yalnız yön':'direction','Yön ve FP16 payı':'both'}
    def result(label):
        key=labels[label]
        i=doc['names'].index(key)
        for tag in ('P','Q','opposite'):
            pair=doc['results'][tag]
            yield ' / '.join(f(pair[s]['stat']['all']['new'][i],0) for s in ('0','1'))
        z=energy['full'][key]
        for k in ('X','Q','N1','N3'):yield f(z[k],5)
    sources={'Eksik pay':'gap','Mica':'identity','Shale':'learned','Aynı faz':'same_slot',
             'Görüntü farkı':'image_delta','Kalıntı':'phase_residual'}
    def rank(label):
        r=scores[sources[label]]
        for k in ('pooled','mean','minimum'):yield f(r[k],4)
        yield f(r['paired']['score'],4)
    return f"""<section id="tani">
<div class="eyebrow">18. seri · Ön çalışmalar · CPU</div>
<h2>Renk adımını önlemenin bedeli</h2>
<p>İlk üç sütunda %50 güvende iki fazın yeni renk adımı sayıları yer alıyor. Son dört sütun tam güvenle 96 eğitim bölgesinde ölçüldü. Renk yönünü sabitlemek P değişiminde sıçramaları önledi. Q değişiminde sorun sürdü. İki işlemi birlikte uygulayınca tam güvendeki Q uzaklığı 1,93268 oldu. Gerekli alt sınır 1,94 olduğu için bu çözüm elendi.</p>
{table('Yarım güvenli adımlar ve tam güvenli merkez',('P','Q','Ters','X','Q uzaklığı','N1','N3'),list(labels),result)}
<details><summary>Geçmişe başka bir yüzey karıştığı nasıl anlaşılır?</summary>
<p>Driftwall’da 203.168 kısmi güven örneğinde 52.024 karışma bulundu. AUC, karışan noktaya daha yüksek puan verme olasılığıdır. 0,5 rastgele sıralamaya karşılık gelir. Son sütunda yalnız gecikmiş vektörde sorun çıkan 9.856 nokta doğru vektörle eşleştirildi. Bu incelemede yeni bir görüntü adayı çalıştırılmadı.</p>
{table('Sıralama',('Birleşik AUC','Ortalama','En düşük','Eşlenik'),list(sources),rank)}
</details>
<p>Yeni Fern sahnesi, RGB değeri aynı kalırken yüzeyin değiştiği 12.392 merkezi içeriyor. Bu sınav ilk kez bir sonraki adaylar dondurulduktan sonra kullanılacak.</p></section>"""

def build():
    data=read('all')+sum((read(k+'_summary')[2:] for k in
                           ('joint','tonal','flow','band','nullspace','gap','spectrum','support')),[])
    assert len(data)==69 and list(read('support_regressions'))==NEW and all(read('support_regressions').values())
    body=chapter(data)+diagnostics()+spectrum(data)+focus(data)+details()+view(data)+stage(data)+block(data,read('joint_extra'),read('tonal_extra'),read('energy_tonal'))
    page=render(data,read('extended'))
    a=page.index('Son seride Combined')
    b=page.index('Fiziksel ekran',a)
    page=page[:a]+('Mica, düz koyu duvarda ortalama izi %46,85 ve dalgalanmayı %24,19 azalttı. '
                    'İnce çizgilerde 94 yeni renk adımı ve duruşta kayıplar var. ')+page[b:]
    assert page.count('<section id="toplam"')==1
    return (page.replace('<section id="toplam"',body+'<section id="toplam"')
            .replace('Sade V4 · Odak araştırması','Sade V4 · Karşı katkı')
            .replace("let active=candidates.find(r=>r.name==='relief')","let active=candidates.find(r=>r.name==='mica')")
            .replace('Odak araştırması</small>','Karşı katkı</small>')
            .replace('<nav>','<nav><a href="#destek">Son deneyler</a>')
            .replace('Son ikisi NumPy ile Vulkan arasındaki','Son ikisi aday başına 1.337.976 kanalda NumPy ile Vulkan arasındaki')
            .replace('yazılımsal Vulkan karesi','yazılımsal Vulkan karesi · CI'))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    Path(sys.argv[1]).write_text(build())
