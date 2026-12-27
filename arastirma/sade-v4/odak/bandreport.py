"""Offline 13-series comparison. Each diagnostic uses its own eligible controls."""
import sys
from pathlib import Path
from summary import groups,read
from extended_report import number as f,table
from report import render
from flowreport import stage
from jointreport import block

NEW=groups['band'][1].split()


def view(data):
    extra=read('band_extra')
    v=read('veil')
    s=read('bandsteps')
    p=read('bandphase')
    e=read('energy_band')['test']['all']['methods']
    l=read('long_band')
    rows={r['name']:r for r in data}
    names=v['names']
    def still(n):
        assert abs(rows[n]['n3']-e[n]['N3'])<1.e-10
        for k in ('N3','N1','X','Q'):yield f(e[n][k],5)
        for k in ('X','Q'):yield f(e[n]['paired'][k]['lower'],0)
        yield f(e[n]['N3_worse'],0)
    def veil(n):
        i=names.index(n)
        for zone,col in [('all','mae'),('all','temporal'),('final','mae')]:
            item=extra['veil']['fp16_rgb8'][zone][col]
            yield f(item['values'][i],4)
            yield f(item['losses'][i],0)
        for zone in ('clear','final'):
            yield f(extra['veil']['fp16_rgb8'][zone]['new_colour']['values'][i],0)
    def worst(n):
        j=names.index(n)
        delta,before,after,i,t,x,y=v['peaks']['fp16_rgb8']['all']['patch_growth'][j]
        yield list(v['cases'])[i]
        yield str(t)
        yield f'({x}, {y})'
        yield from (f(z,4) for z in (before,after,delta))
    def phase(n):
        i=s['names'].index(n)
        a=s['groups']['P/all']
        for k in ('mean','p99'):yield f(a[k][i])
        for k in ('new','rounding_required'):yield f(a[k][i],0)
        yield f(p['expected'][i],2)
        yield f(p['possible'][i],0)
        yield f(p['persistent'][i],0)
    def long(n):
        i=l['names'].index(n)
        for mode in ('exact','degraded'):
            for zone in ('all','stop'):
                a=l['groups'][mode+'/'+zone]
                yield f(a['temporal']['mean'][i],4)
                yield f(a['temporal']['worse'][i],0)
    def numeric(n):
        row=extra['parity'][n]
        for k in ('common','dark_motion'):
            r=row[k]
            yield f(r['max_rgb8'],8)
            yield f(r['over_limit'],0)
            yield f(r['rgb8_changed'],0)
    return f"""<section id="bant">
<div class="eyebrow">13. seri · Bant · 3,00</div>
<h2>Kamera durunca ne kaldı?</h2>
<p>İki yarı saydam katman koyu bir duvarın önünde ters yönlerde hareket ediyor. Kamera iki kez duruyor. Dört adayda da zamansal hata, 48 akışın hiçbirinde V3’ü aşmadı. Son sabit bölümde her aday en az 36 akışta daha yüksek RGB hatası verdi.</p>
{table('Yarı saydam hareket',('RGB','Kayıp / 48','Zaman','Kayıp / 48','Son RGB','Kayıp / 48','Açıkta yeni renk','Sonda yeni renk'),names,veil)}
<p class="small">İşlemci simülasyonu, FP16 ardından RGB8. RGB ortalama mutlak hata, zaman ise hareketle taşınan hatadaki değişimin kareli ortalamasının karekökü. Kayıp, V3’ten kötü olan akışların sayısı. İki boyut, 36 ve 72 kare/sn, iki dönüşüm, iki faz ve üç hareket rehberi kullanıldı. 2.136 kare ve boş duvar eşleri.</p>
<details open><summary>En fazla gerileyen 5 × 5 bölge</summary>
{table('Yerel hata artışı',('Boyut / hız / vekil / faz / rehber','Kare','Merkez','V3','Aday','Artış'),NEW,worst)}
<p class="small">Her satır aynı kare ve aynı konumda iki yöntemin farkını en büyük yapan bölgeyi gösterir. Kareler sıfırdan sayılır. Rehberler baskın yüzey, gecikmiş vektör veya kusurlu vektör olabilir.</p></details>
<h2>Renk yönü ve bir kodluk değişim</h2>
<p>P, ilk geçişin rengi. İkinci geçiş Q sabit tutulurken P’nin tek bir kanalını bir kod oynattık. 96 eğitim bölgesinden seçilen 31.104 merkezde 183.768 geçerli değişim oluştu. V3’ün rengi bunların 141.141’inde sabit kaldı. Son üç sütun yuvarlama eşiğinin varsayımsal olarak bir kod boyunca değiştirilmesini gösterir.</p>
{table('Bir kodluk değişim',('Ham ort.','Ham %99','Yeni adım','Yalnız yuvarlamayla','Eşik ort.','Bazı eşikler','Tüm aralıklar'),s['names'],phase)}
<p class="small">Yalnız yuvarlamayla oluşan adımlar, yeni adımların alt kümesidir. Sınavın asıl yuvarlama kuralı değiştirilmedi. Bu tanı gerçek oyundaki hata sıklığını vermez.</p>
<details open><summary>NVIDIA ile aynı sahnedeki 288 bölge</summary>
<p>Yeni dört yöntemde de N3 ortalaması düştü. N1 ortalaması arttı. X giriş, Q ikinci geçiş. Bunlara uzaklığın azalması yerel etkinin zayıflayabileceğini gösterir.</p>
{table('NVIDIA ve yerel etki',('N3','N1','X RMS','Q RMS','X azaldı','Q azaldı','N3 kaybı / 288'),names,still)}
</details>
<details><summary>43.200 karelik işlemci tekrarı</summary>
<p>Hareketle taşınan hata değişimi. Her koşulda ilk 12 saniyede doğru, ikinci 12 saniyede bozuk hareket vektörü kullanılıyor. Kolon çiftlerinde önce ortalama, sonra V3’e göre kayıp görülen koşul sayısı var.</p>
{table('Uzun kamera hareketi',('Doğru','Kayıp / 32','Duruş','Kayıp / 32','Bozuk','Kayıp / 32','Duruş','Kayıp / 32'),['V3','shield',*NEW],long)}
</details>
<details><summary>İşlemci ile yazılımsal Vulkan arasındaki fark</summary>
<p>Ortak dört grupta ve yeni koyu renk grubunda 23.766.912 kanal karşılaştırıldı. Ellipse’te 0,0001 kod sınırı aynı gri örnekte aşıldı. Alternatif toplama sıraları bu kaydı değiştirmiyor.</p>
{table('Beş aritmetik grubu',('Eski tepe','İhlal','RGB8 farkı','Yeni tepe','İhlal','RGB8 farkı'),NEW,numeric)}
</details></section>"""


def build():
    data=read('all')+sum((read(k+'_summary')[2:]for k in ('joint','tonal','flow','band')),[])
    assert len(data)==53 and list(read('band_regressions'))==NEW and all(read('band_regressions').values())
    body=view(data)+stage(data)+block(data,read('joint_extra'),read('tonal_extra'),read('energy_tonal'))
    page=render(data,read('extended'))
    a=page.index('Son seride Combined')
    b=page.index('Fiziksel ekran',a)
    page=page[:a]+('Ellipse, yazılımsal Vulkan’da düz koyu yüzeylerde ortalama izi %48,54 ve dalgalanmayı %21,32 düşürdü. '
                    'Ani ışık hatası %10,75 arttı ve çizgilerde 474 yeni renk adımı oluştu. ')+page[b:]
    assert page.count('<section id="toplam"')==1
    return (page.replace('<section id="toplam"',body+'<section id="toplam"')
            .replace('Sade V4 · Odak araştırması','Sade V4 · Bant')
            .replace("let active=candidates.find(r=>r.name==='relief')","let active=candidates.find(r=>r.name==='ellipse')")
            .replace('Odak araştırması</small>','Bant araştırması</small>')
            .replace('<nav>','<nav><a href="#bant">Son deneyler</a>')
            .replace('yazılımsal Vulkan karesi','yazılımsal Vulkan karesi · CI'))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    Path(sys.argv[1]).write_text(build())
