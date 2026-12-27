"""An offline report. It accepts only complete recorded cohorts including rejected results."""
import sys
from pathlib import Path
from summary import read,groups
from extended_report import table,number as f
from report import render

J = groups['jointfit'][1].split()
T = groups['tonal'][1].split()


def block(data,joint,tonal,energy):
    records = {r['name']:r for r in data}
    methods = ['V3','shield','track','settle','combined',*J,*T]
    assert energy['methods']==methods and all(n in energy['test']['all']['methods'] for n in methods)
    def color(n):
        v = records[n]
        en = energy['test']['all']['methods'][n]
        assert abs(en['N3']-v['n3'])<1e-10 and abs(en['N1']-v['n1'])<1e-10
        m = (tone if n in T else prev)[n]
        yield from [f(v['n3'],5),f(v['n1'],5),f(v['tilesWorse'],0),f(m['light'],4),f(m['detail'],4),
                    f(m['paired']['detail']['worse'],0),f(m['introduced'],0)]
    def power(n):
        en = energy['test']['all']['methods'][n]
        yield from [f(en['X'],5),f(en['Q'],5),f(en['paired']['X']['lower'],0),f(en['paired']['Q']['lower'],0),
                    f(en['N3_lower_and_Q_lower'],0)]
    def wall(n):
        v=records[n]
        yield from [f(v[k],5) for k in ('flatTrail','flatFluct')]
        yield f(v['flatWorse'],0)
        yield from [f(v[k],5) for k in ('textureTrail','textureFluct','wallTrail','wallFluct','light')]
    prev=read('material_jointfit')['targets']['N3']['all']['methods']
    tone=read('material_tonal')['targets']['N3']['all']['methods']
    def unseen(n):
        v=tonal['unseen'][n]
        yield from [f(v[k],4)for k in ('rgb','delta','stopped','first','second')]
        yield from [f(v['losses']['all_mae'],0),f(v['new_step'],0),f(v['new_colour'],0)]
    sync = read('synced')
    def decomposition(n):
        i=sync['names'].index(n)
        row=sync['groups']['raw/rgb/all']
        yield from (f(row[k][i],4) for k in ('E2','S2','H2','cross','net'))
    def paired(n):
        a,b=(joint[k][n]for k in ('without_centre','diagonal'))
        yield from [f(a['new']['value'],0),f(b['new']['value'],0)]
        yield from [f(b[k]['value'],5) for k in ('trail','fluctuation','stopped')]
        yield f(len(b['fluctuation']['losses']),0)
    def numeric(n):
        r=(joint if n in J else tonal)['parity'][n]
        yield from (f(r['maximum'],9),f(r['over'],0),f(r['rounded'],0),f(records[n]['math'],0))
    def cpu(n):
        a,b=joint['surface'].values()
        z=joint['long'][n]
        yield from [f(a[n]['new_step'],0),f(b[n]['new_step'],0),f(a[n]['new_colour'],0),
                    f(b[n]['new_colour'],0),f(a[n]['rgb'],4),f(b[n]['rgb'],4),
                    f(z['exact/stop'],0),f(z['degraded/stop'],0)]
    worst=tonal['unseen']['agate']['patch']
    assert worst['case']=='different/88/fine/0/missing' and worst['frame']==18
    return f"""
<section id="merkez" style="margin:38px 0">
<div class="eyebrow">10. ve 11. seri · 3,00 · Yazılımsal Vulkan</div>
<h2>Hareketin iziyle duvarın dalgalanması</h2>
<p>Ochre, aşağıdaki yedi hata ortalamasında V3’ten daha düşük değerler verdi. Düz duvarın en kötü dalgalanma farkı ilk vekilde 45 kare/sn hızda +0,01476 oldu. Aynı vekilde 30 kare/sn hızda iz V3’ten 0,01564 kod fazlaydı. Koyu dokuda tepe hata dört koşulun ikisinde yükseldi. En yüksek değer 16 koddan 17 koda çıktı.</p>
<p>Relief düz koyu duvarın sekiz koşulunda da iz hatasını V3 düzeyinde veya altında tuttu.
Dalgalanma altı koşulda azaldı, ikisinde arttı. Renkli duvardaki dalgalanma ise sekizinde de arttı.
Son dört yöntem aynı geçici düzeltmeyi kullanıyor. Yalnızca renk hesabı değişti.</p>
{table('Düz yüzey ve koyu doku',('Düz iz','Düz değişim','Kayıp / 8','Doku izi','Doku değişimi','Renkli iz','Renkli değişim','Işık izi'),methods,wall)}
<p class="small">Kayıp, düz koyu yüzeyde V3’ten fazla dalgalanma görülen koşul sayısıdır. Ortalamalar iki vekil içindir. Oyun süresi ve fiziksel FPS ölçümü yoktur.</p>
<h2>Kısmi örtüde ani duruş</h2>
<p>Önceden ayrılan 120 akışın 4.720 karesi işlemcide sınandı. Örtü merkezden geçerken duruyor. Hızlar 32, 56 ve 88 kare/sn. Gecikmiş, kenarda sıfırlanmış ve doğru hareket vektörleri ayrı girdiler.
Dört yeni yöntemde de kareler arası hata değişimi 120 koşulun hiçbirinde artmadı. Renk hatası ise bazı koşullarda büyüdü.</p>
{table('Yeni akışlarda açılma ve duruş',('RGB','Değişim','Duruş','İlk açık','İkinci açık','RGB kaybı / 120','Yeni RGB','Yeni renk'),methods[:5]+['relief']+T,unseen)}
<p class="small">RGB, üç geçişli vekil hedefe göre ortalama mutlak hatadır. Açılma ve yeni adımlar aynı sahnenin boş eşine göredir.
Agate için 88 kare/sn hızda kenar vektörü eksik olduğunda 18. karenin (9, 11) merkezli 5 × 5 bölgesindeki hata
{f(worst['ref'],4)} değerinden {f(worst['observed'],4)} değerine çıktı. Bu, Agate’in V3’e göre en büyük bölgesel artışıydı.</p>
<details open><summary>İki katkı da güncelse hata ne kadar kalıyor?</summary>
<p>Aynı 120 akışta iki katkıyı da her karede yeniden hesapladık. Bu işlemci deneyi tek fazın taşınmasıyla oluşan farkı ayırır.
Ürün için ek hesap önerisi değildir. S tam güncel durumda kalan RGB hatası, H olağan akışa dönünce oluşan farktır. Toplam E² = S² + H² + 2SH. Birim kod².</p>
{table('Hata kaynakları',('Toplam E²','Güncel S²','Geçmiş H²','Etkileşim 2SH','Geçmişin net etkisi'),sync['names'],decomposition)}
<p class="small">Son dört yöntemde geçmişin net etkisi V3’ten küçük. İki katkı da güncel olduğunda kalan hata ise V3’ten büyük. Ham RGB ortalaması 725.040 piksel ve zaman örneğine dayanır.</p>
</details>
<details><summary>Önceki merkez gerçekten neyi değiştirdi?</summary>
<p>Aynı Vulkan programında yalnız önceki merkez değişimini kaydeden satırı kaldırdık.
İki koşuda toplam 3.072 kare işlendi. Dört kontrol ve Plane’in çıktıları bayt bayt aynıydı. Aşağıdaki son dört sütun işaret açıkken ölçüldü.</p>
{table('Merkez değişiminin etkisi',('Kapalı · yeni renk','Açık · yeni renk','İz','Dalgalanma','Duruş','Kayıp / 8'),['V3','shield','track','settle',*J],paired)}
<p>176 akışlık ayrı işlemci deneyinde ilk ölçüm önceki ham rengi görmüyor. İkinci ölçümde yeniden örneklenen merkez verildi. Vulkan her pikselde bu veriyi okuyamıyor.
Son iki sütunda başka bir 43.200 karelik işlemci deneyinin duruş anındaki yeni renk adımları var.</p>
{table('Yüzey ve uzun izleme',('RGB I','RGB II','Renk I','Renk II','Hata I','Hata II','Doğru vektör','Bozuk vektör'),J,cpu)}
</details>
<h2>Dokuz görüntüde ışık, ayrıntı ve renk</h2>
<p>Aynı The Witcher 3 sahnesinin üç stili, 96 eğitim ve daha önce ayrılmış 288 ölçüm bölgesi. N3 ile N1, kaydedilmiş iki farklı NVIDIA çıktısı. Tek bir sahne farklı oyunlara genellenemez.
Renkli yüzeylerin derinliği, gerçek materyal tepkisi ve hareketli NVIDIA eşlemesi bu ölçümle doğrulanamaz.</p>
{table('Durağan görüntüde kayıplar',('N3','N1','N3 kaybı / 288','Işık','Ayrıntı','Ayrıntı kaybı / 288','Yeni dış aşım'),methods,color)}
<p class="small">Yeni dış aşım, V3’ün en fazla bir kod saptığı yerlerde adayın yerel parlaklık aralığını bir koddan fazla aştığı pikselleri sayar. Görsel olarak doğrulanmış halo sayısı değildir.</p>
<details><summary>Etkiyi azaltarak kazanım sağlandı mı?</summary>
<p>X başlangıç rengi, Q ikinci geçiş. İki RMS değişimi son sınır uygulanmış görüntüde hesaplandı. Etki genel ortalamada büyürken tek tek bölgelerde azalabiliyor. Son sütun N3 hatasıyla birlikte ek etkinin de azaldığı bölge sayısını veriyor.</p>
{table('Etki ölçümü',('X RMS','Q RMS','X azaldı','Q azaldı','N3 ve Q azaldı'),methods,power)}
</details>
<details><summary>CPU ile Vulkan arasındaki 0,0001 kod sınırı</summary>
<p>Aday başına 5.351.904 kanal karşılaştırması, dört girdi grubu ve iki faz. SPIR-V sekmesi yalnız ilk grubu gösterir.
Vellum ile Agate sayısal denetimi geçemedi. Geçici işlem sırası deneyleri ilk sonuçların yerine konmadı.</p>
{table('Dört girdi grubu',('En büyük fark','Sınır aşımı','Farklı RGB8','Aritmetik komut'),J+T,numeric)}
</details>
</section>"""


def build():
    data=read('all')+read('joint_summary')[2:]+read('tonal_summary')[2:]
    assert len(data)==45 and all(read(k) for k in ('joint_regressions','tonal_regressions'))
    body=block(data,read('joint_extra'),read('tonal_extra'),read('energy_tonal'))
    page=render(data,read('extended'))
    start=page.index('Son seride Combined')
    end=page.index('Fiziksel ekran',start)
    page=page[:start]+('Ochre koyu düz duvarda ortalama izi %32,05, dalgalanmayı %3,14 azalttı. '
                      'Yine de sekiz koşulun beşinde dalgalanma arttı. İnce çizgilerde 492 yeni renk adımı görüldü. ')+page[end:]
    assert page.count('<section id="toplam"')==1
    return (page.replace('<section id="toplam"',body+'<section id="toplam"')
           .replace('Sade V4 · Odak araştırması','Sade V4 · Merkez ve renk tepkisi')
           .replace("let active=candidates.find(r=>r.name==='relief')","let active=candidates.find(r=>r.name==='ochre')")
           .replace('Odak araştırması</small>','Merkez ve renk tepkisi</small>')
           .replace('<nav>','<nav><a href="#merkez">Son deneyler</a>')
           .replace('yazılımsal Vulkan karesi','yazılımsal Vulkan karesi · CI'))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    Path(sys.argv[1]).write_text(build())
