"""Offline view for the paired reconstruction and history experiment."""
import sys
from pathlib import Path
from summary import groups,read
from supportreport import chapter as support,diagnostics,spectrum,table,render,focus,details,view,stage,block,f

NEW=groups['lock'][1].split()
BOTH=['V3','shield','galena','iris','mica',*NEW]

def chapter(data):
    energy=read('energy_lock')
    ex=read('lock_extra')
    med=ex['scenes']['fern/event/fp16_rgb8']
    drift=read('fern')
    hair=read('glint_lock')
    chase=read('chase_lock')
    rows={r['name']:r for r in data}
    lamp=read('locklight')['report']
    probe=read('lockprobe')
    long=read('long_lock')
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
        for mask,k in (('all','mae'),('all','temporal'),('alias','mae'),('alias_flat','mae'),
                      ('illumination','mae'),('reveal','trail'),('final','mae'),('all','detail')):
            yield f(med[mask][k]['values'][j],4)
    def events(n):
        j=drift['names'].index(n)
        for k in ('new_moved_step','new_moved_colour'):yield f(med['alias'][k]['values'][j],0)
        for mask,k in (('all','mae'),('all','temporal'),('alias_flat','mae'),('reveal','trail'),('final','mae')):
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
        a=ex['parity'][n]['total']
        yield f(a['max_rgb8'],8)
        for k in ('over_limit','fp16_changed','rgb8_changed'):yield f(a[k],0)
        for k in ('math','reads','writes','barriers'):yield f(rows[n][k],0)
    assert drift['names']==BOTH
    return f"""<section id="yon">
<div class="eyebrow">18. seri · Renk yönü · 3,00</div>
<h2>İz azaldı, duruşta renk hatası kaldı</h2>
<p>Jasper, yazılımsal Vulkan’da düz koyu yüzeyin sekiz ve dokulu koyu yüzeyin dört koşulunda ortalama izi ve dalgalanmayı V3’e göre azalttı. Renkli duvar, ince çizgiler ve duruş hâlâ sorunlu.</p>
<h3>Aynı renkte farklı yüzeyler</h3>
<p>İki ince dalın arkasında değişen ışık ve koyu bir duvar var. Bağımsız Fern işlemci sınavında 32 koşul ve 401.280 merkez ölçüldü. Eş renk sütunu önceki yüzeyin değişip merkez renginin aynı kaldığı örnekleri gösterir. Düz alt kümede dört komşunun da renkleri eşit. Son sütun kenar hatasıdır. Düşük değer daha iyi.</p>
{table('Bitki ve gölge',('RGB','Zaman','Eş renk','Düz alt küme','Işık','Açılma izi','Duruş','Kenar'),BOTH,moving)}
<details open><summary>Yeni adımlar ve gerileyen koşullar</summary>
<p>İlk iki sütun eş renk grubunda, hareketle eşleştirilen merkezlerdeki yeni olayları sayıyor. Diğer sütunlar V3’ten daha kötü sonuç alınan koşul sayısını gösteriyor.</p>
{table('Yerel ve toplu kayıplar',('RGB adımı','Renk adımı','RGB / 32','Zaman / 32','Düz / 32','İz / 32','Duruş / 32'),BOTH,events)}
</details>
<details><summary>En çok bozulan 5 × 5 bölge ve kare</summary>
<p>V3’e göre hatası en çok artan alan ve kare ayrı ayrı aranır. Kare numarası sıfırdan başlar.</p>
{table('Yerel gerilemeler',('Alan koşulu','Kare','Merkez','V3','Aday','Kare koşulu','Kare','V3','Aday'),NEW,worst)}
</details>
<h2>İlk karedeki fark</h2>
<p>Ani ışık değişiminde ilk üç kareyi ve altı karelik ortalamayı yazılımsal Vulkan ile ölçtük. Altı kare ortalamasında Jasper 12 geçişte iyileşti, altısında geriledi. Son iki sütun V3’e göre en yüksek hata artışını ve koşulunu gösterir.</p>
{table('Işık geçişi',('İlk','İkinci','Üçüncü','Altı kare','Kayıp / 18','Artış','Koşul'),BOTH,glow)}
<h2>Bir kodluk değişim</h2>
<p>X ile Q sabitken yalnız P bir kod değişiyor. Hücrelerde iki faz ayrı. V3 karşılaştırmasında renk farkı değişmezken adayda bir kodu aşan adımlar sayıldı. Her faz ve güven düzeyi için 196.608 yapay giriş var. Bu sayılar oyundaki sıklığı göstermez.</p>
{table('Kısmi güven ve renk',('%100','%75','%50','%25','%0'),probe['names'],perturb)}
<h2>NVIDIA karşılaştırması</h2>
<p>Witcher 3’ün tek sahnesinde eğitimden ayrılan 288 bölge. N1 ve N3 birbirinden farklı iki NVIDIA görüntüsüne RMS uzaklıktır. X ve Q, sırasıyla giriş ve ikinci geçişe uzaklığı ölçer. Son sütunda N3 hatası artan bölgeler var. Yeni yöntemler iki farklı eğitim bütçesi kullanıyor.</p>
{table('Üç stil',('N1','N3','X','Q','Standard N3','Natural N3','Cinematic N3','Kayıp / 288'),['V3','helium','galena','iris','mica',*NEW],target)}
<details><summary>Önceki sahneler ve 43.200 karelik kamera testi</summary>
<p>İki ayrı işlemci sahnesinde önce delikli yüzey, sonra saç ve parlama sonuçları var. Her grupta son sütun duruşta gerileyen koşul sayısıdır. Alttaki uzun dizide doğru ve bozulmuş hareket vektörleri ayrı gösterilir.</p>
{table('Önceki iki sahne',('Kısmi','İz','Duruş','Kayıp','Saç','İz','Duruş','Kayıp'),['V3','shield','galena',*NEW],repeat)}
{table('Uzun duruş',('Doğru RGB','Kayıp','Zaman','Kayıp','Bozuk RGB','Kayıp','Zaman','Kayıp'),['V3','shield',*NEW],duration)}
</details>
<details><summary>Sekiz sayısal sınav ve statik maliyet</summary>
<p>Aday başına 8.301.024 kanal. FP16 ve RGB8 kodlamalarında fark görülmedi. V3’te 10.754 aritmetik komut, 674 okuma, 131 yazma ve 15 bariyer var. Gerçek GPU performansı ölçülmedi.</p>
{table('Sayısal farklar',('Tepe','İhlal','FP16','RGB8','Aritmetik','Okuma','Yazma','Bariyer'),NEW,parity)}
</details>
<h2>19. seri için saklama deneyi</h2>
<p>Yalnız işlemci tanısı. Jasper’ın 192 çizgi koşulunda renk kanallarını birlikte yuvarlayınca eski 74 sıçramanın 66’sı kayboldu. Sekizi kaldı, sekiz yeni sıçrama doğdu. Toplam 16. Bu çıktı Jasper’ın Vulkan veya NVIDIA sonuçlarına dahil edilmedi.</p>
</section>"""

def build():
    data=read('all')+sum((read(k+'_summary')[2:] for k in
                           ('joint','tonal','flow','band','nullspace','gap','spectrum','support','lock')),[])
    assert len(data)==73 and list(read('lock_regressions'))==NEW and all(read('lock_regressions').values())
    body=chapter(data)+support(data)+diagnostics()+spectrum(data)+focus(data)+details()+view(data)+stage(data)+block(data,read('joint_extra'),read('tonal_extra'),read('energy_tonal'))
    page=render(data,read('extended'))
    a=page.index('Son seride Combined')
    b=page.index('Fiziksel ekran',a)
    page=page[:a]+('Jasper, düz koyu duvarda ortalama izi %47,58 ve dalgalanmayı %30,76 azalttı. '
                    'NVIDIA 3,00 hatası %4,96 arttı. İnce çizgilerde 74 yeni renk adımı var. ')+page[b:]
    assert page.count('<section id="toplam"')==1
    return (page.replace('<section id="toplam"',body+'<section id="toplam"')
            .replace('Sade V4 · Odak araştırması','Sade V4 · Renk yönü')
            .replace("let active=candidates.find(r=>r.name==='relief')","let active=candidates.find(r=>r.name==='jasper')")
            .replace('Odak araştırması</small>','Renk yönü</small>')
            .replace('<nav>','<nav><a href="#yon">Son deneyler</a>')
            .replace('Son ikisi NumPy ile Vulkan arasındaki','Son ikisi aday başına 1.337.976 kanalda NumPy ile Vulkan arasındaki')
            .replace('yazılımsal Vulkan karesi','yazılımsal Vulkan karesi · CI'))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    Path(sys.argv[1]).write_text(build())
