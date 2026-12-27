"""Extend the offline comparison without overwriting the previous reports."""
import sys
from pathlib import Path
from summary import read,groups
from extended_report import number as f,table
from report import render
from jointreport import block

NAMES=groups['flow'][1].split()


def stage(data):
    extra=read('flow_extra')
    expo=read('flowrepeat')
    old=read('tonal_extra')['unseen']
    lattice=read('lattice')
    energy=read('energy_flow')['test']['all']['methods']
    assert extra['lattice']==lattice['groups']['fp16_rgb8/all']
    assert extra['repeat']['V3']==old['V3']
    all_rows={r['name']:r for r in data}
    methods=['V3','shield','settle','relief','ochre',*NAMES]
    def regular(n):
        v=extra['repeat'][n] if n in NAMES else old[n]
        yield from (f(v[k],4)for k in ('rgb','delta','stopped'))
        yield from (f(v['losses'][k],0)for k in ('all_mae','all_delta','stopped_mae'))
        yield f(v['new_colour'],0)
    def clean(n):
        v=energy[n]
        assert abs(v['N3']-all_rows[n]['n3'])<1.e-10 and abs(v['N1']-all_rows[n]['n1'])<1.e-10
        yield from (f(v[k],5) for k in ('N3','N1','X','Q'))
        yield from (f(v['paired'][k]['lower'],0) for k in ('X','Q'))
        yield f(v['N3_worse'],0)
    def synced(n):
        j=expo['synced_names'].index(n)
        for name in ('E2','S2','H2','cross'):
            yield f(expo['synced']['raw/rgb/all'][name][j],4)
        yield f(expo['synced']['raw/rgb/stopped']['S2'][j],4)
    def summary(n):
        j=lattice['names'].index(n)
        a=extra['lattice']
        yield from (f(a[k][j],4)for k in ('mae','dt'))
        yield from (f(a[k][j],0)for k in ('mae_losses','dt_losses','new'))
        yield from (f(a[k][j][0],3)for k in ('pixel','patch','patch_loss'))
    def phases(n):
        j=lattice['names'].index(n)
        yield from (f(lattice['groups']['fp16_rgb8/'+k]['mae'][j],4)for k in
                    ('thin','open','stop','light','cut','end'))
    def plate(n):
        i=lattice['names'].index(n)
        panels=read('lattice_end')['panels']
        for k in ('old/old','old/new','new/old','new/new'):
            values=[s['all']['mae'][i]for key,s in panels[k].items()if key.endswith('/fp16_rgb8')]
            assert len(values)==3
            yield f(sum(values)/3.,4)
    def loc(n):
        j=lattice['names'].index(n)
        delta,key,t,x,y=extra['lattice']['patch_loss'][j]
        yield key
        yield str(t)
        yield f'({x}, {y})'
        yield f(delta,4)
    return f"""
<section id="akis" style="margin:38px 0">
<div class="eyebrow">12. seri · Yerel kestirim · 3,00</div>
<h2>Hareket boyunca ve duruşta</h2>
<p>Drift son artışı sürdürür. Traverse ve Axial önceki iki artışın yön ve büyüklüğünden yenisini kestirir. Margin, Drift ile aynı hareket varsayımını kullanır. İlk NVIDIA çıktısına olan eğitim hatasının üst sınırı daha sıkıdır.</p>
<p>Önceki 120 işlemci akışında dört yöntemin de genel RGB hatası ve kareler arası hata değişimi hiçbir koşulda V3’ü aşmadı. Duruş tek başına ölçüldüğünde 54 ile 66 arasında kayıp görüldü. Yeni renk adımları da sürdü.</p>
{table('Kısmi örtü tekrarı',('RGB','Değişim','Duruş','RGB kaybı','Değişim kaybı','Duruş kaybı','Yeni renk'),methods,regular)}
<details><summary>İki katkı güncelken ve geçmiş taşınırken</summary>
<p>Ham renk kodlarının kare ortalamaları. S, iki katkı aynı anda güncelse kalan hata. H, olağan geçmişten kaynaklanan fark. E² = S² + H² + 2SH. Duruş dışındaki sütunlar bütün akışı kapsıyor.</p>
{table('Yerel kestirim hatası',('Toplam E²','Güncel S²','Geçmiş H²','Etkileşim 2SH','Duruş S²'),['V3',*NAMES],synced)}
</details>
<h2>Dönen kafes ve hareketli koyu zemin</h2>
<p>72 yeni işlemci akışı ve 5.112 kare. İnce teller dönüyor, kamera yatay ve dikey hareket ediyor. Duruşu bir ışık sıçraması ve sert sahne geçişi izliyor. Hızlar 24, 48, 72 ve 120 kare/sn. Üç yapay renk dönüşümünün üç kez uygulanması hedef kabul edildi. Bu deneyin NVIDIA veya fiziksel ekran kartı ölçümü yok.</p>
{table('Yeni kafes sınavı',('RGB','Değişim','RGB kaybı / 72','Değişim kaybı / 72','Yeni renk','Piksel tepe','5 × 5 tepe','5 × 5 artış'),methods,summary)}
<p class="small">Hatalar FP16 ve ardından RGB8 dönüşümünden sonra ölçüldü. Son sütun aynı kare ve konumda V3’ten en büyük bölgesel hata artışıdır. Yeni renk sayımı için giriş rengi ve V3’ün iki renk farkı sabit olmalı.</p>
<details open><summary>En zor bölgeler ve sahne geçişleri</summary>
{table('Kafes aşamaları',('İnce tel','Açılma','Duruş','Işık','Kesme','Son üç kare'),methods,phases)}
<p class="small">Aşağıdaki koşul sırası kare hızı, hareket vektörü, dönüşüm ve ilk fazdır. Vektörlerde true baskın yüzeyi, late bir önceki hareketi, drop sıfır vektörünü belirtir. Kare numarası ısınma dahil sıfırdan başlar.</p>
{table('En büyük bölgesel artış',('Koşul','Kare','Merkez','5 × 5 artış'),NAMES,loc)}
</details>
<h2>Son üç karenin renk hatası</h2>
<p>Dört adayın son üç karedeki ortalama RGB hatası 72 akışta da V3’ü geçti. Bu noktada aynı üç hedef görüntü tekrarlanıyor. Geçmişsiz kontrol aynı hataları verdi. Tel ve zemini sabit geometride ayrı ayrı değiştirdik.</p>
{table('Aynı geometri ile değişen renkler',('İlk renkler','Yalnız tel değişti','Yalnız zemin değişti','İkisi de değişti'),['V3',*NAMES],plate)}
<p class="small">İlk zeminde dört yöntemin de genel ortalaması daha iyi. İkinci zeminde dört yöntem de geriledi. Son açık zeminde Traverse’ın yalnız yerel kestirim hatası 0,1998, öğrenilmiş renk hatası 4,2659 ve iki terimle çıkışı 3,0162 kod. V3’ün aynı alandaki hatası 2,4485 kod.</p>
<h2>Bir stil eğitim dışında kalınca</h2>
<p>96 eğitim bölgesini üç stil ve dört konum ayrımıyla yeniden böldük. Ayrılmış 288 bölgeyi bu işlemde kullanmadık. 112 aramanın sonucunda her dışarıda tutulan stilde en az bir hedef kötüleşti. Aşağıdaki tabloda 96 bölgenin tamamıyla öğrenilen adayların ayrı 288 bölgedeki sonuçları var.</p>
{table('Yeni adaylarda renk ve etki',('N3','N1','X RMS','Q RMS','X azaldı','Q azaldı','N3 kaybı / 288'),methods,clean)}
<p class="small">X ilk görüntü, Q ikinci geçiş. Sonucun bunlara uzaklığı efekt gücünü izlemeye yardımcı olur. N1 ve N3 ayrı NVIDIA referanslarıdır. Adayların hiçbirinde iki hata birden düşmedi.</p>
</section>"""


def build():
    data=read('all')+read('joint_summary')[2:]+read('tonal_summary')[2:]+read('flow_summary')[2:]
    assert len(data)==49 and list(read('flow_regressions'))==NAMES
    assert all(read('flow_regressions').values())
    body=stage(data)+block(data,read('joint_extra'),read('tonal_extra'),read('energy_tonal'))
    page=render(data,read('extended'))
    a=page.index('Son seride Combined')
    b=page.index('Fiziksel ekran',a)
    page=page[:a]+('Drift, 120 hareket akışının hiçbirinde ortalama RGB hatasıyla V3’ü aşmadı. '
                    'Duruşta 54 akışta geriledi ve 956 yeni renk adımı üretti. ')+page[b:]
    assert page.count('<section id="toplam"')==1
    return (page.replace('<section id="toplam"',body+'<section id="toplam"')
            .replace('Sade V4 · Odak araştırması','Sade V4 · Yerel kestirim')
            .replace("let active=candidates.find(r=>r.name==='relief')","let active=candidates.find(r=>r.name==='drift')")
            .replace('Odak araştırması</small>','Yerel kestirim</small>')
            .replace('<nav>','<nav><a href="#akis">Son deneyler</a>')
            .replace('yazılımsal Vulkan karesi','yazılımsal Vulkan karesi · CI'))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    Path(sys.argv[1]).write_text(build())
