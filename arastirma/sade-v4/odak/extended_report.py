"""Üç kamera koşusu ve ince nesne deneyi için denetimli, çevrimdışı HTML."""
from html import escape
import math

SHARED = ("V3", "shield", "arc", "secant", "grad", "firm")
FIRST = ("bridge", "chord", "slew", "lead")
SECOND = ("flux", "orient", "split", "equal")
THIRD = ("reclaim","settle","hinge","balance")
CAMERA = SHARED + FIRST + SECOND + THIRD
PLANTS = ("V3", "shield", "arc", "bridge") + SECOND + THIRD


def metric(data, *path, count=False):
    node = data
    for part in path:
        if not isinstance(node, dict) or part not in node:
            raise ValueError("Ölçüm eksik — " + "/".join(path))
        node = node[part]
    if type(node) not in (float, int) or not math.isfinite(node) or node < 0 or (count and node != int(node)):
        raise ValueError("Ölçüm geçersiz — " + "/".join(path))
    if path[-1] == "worse" and (node > {"camera":32,"foliage":64,"returning":192}[path[0]] or (path[1] == "V3" and node)):
        raise ValueError("Geçersiz koşul sayısı — " + "/".join(path))
    return node


def number(value, digits=3):
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def comparison(value, reference, digits):
    text = number(value, digits)
    if text == number(reference, digits):
        return text
    colour = "up" if value > reference else "down"
    return f'<span class="{colour}">{text}</span>'


def table(label, columns, methods, cells):
    head = "".join(f'<th scope="col">{title}</th>' for title in columns)
    rows = []
    for method in methods:
        group = "Tümü" if method in SHARED else ("1" if method in FIRST else "2" if method in SECOND else "3")
        prefix = f"<td>{group}</td>" if methods == CAMERA else ""
        values = "".join(f"<td>{text}</td>" for text in cells(method))
        attr = ' class="control"' if method == "V3" else ""
        rows.append(f'<tr{attr}><th scope="row">{method.capitalize()}</th>{prefix}{values}</tr>')
    return (f'<div class="scroll" tabindex="0" role="region" aria-label="{label}"><table>'
            f'<thead><tr><th scope="col">Yöntem</th>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def render(data):
    """audit.record() tarafından doldurulan sözlükten bir HTML bölümü üret."""
    def camera_cells(method):
        for field, key, digits in (("all", "rgb", 3), ("all", "temporal", 3),
                                   ("stop", "temporal", 3), ("stop", "worse", 0),
                                   ("stop", "temporal_patch", 2), ("stop", "new_over1", 0)):
            pair = []
            for mode in ("exact", "degraded"):
                stat = {"worse": "worse", "temporal_patch": "max"}.get(key, "mean")
                column = "temporal" if key == "worse" else key
                values = [metric(data, "camera", m, mode+"/"+field, column, stat, count=key == "worse")
                          for m in (method, "V3")]
                if key == "new_over1":
                    # 32 koşulun ağırlıksız aritmetik ortalamasından tam sayıyı geri al.
                    values = [32*v for v in values]
                    if not all(v == int(v) for v in values) or values[1]:
                        raise ValueError("Duruştaki yeni adım toplamı geçersiz")
                pair.append(comparison(*values, digits))
            yield " / ".join(pair)

    def plant_cells(method):
        for field, stat in (("reveal_mae", "avg"), ("halo_mae", "avg"), ("never_mae", "avg"),
                            ("never_mae", "worse"), ("stop_mae", "avg"), ("stop_mae", "worse"),
                            ("steps_new", "total"), ("steps_new_peak", "maximum")):
            digits = 4 if stat == "avg" else 0
            values = [metric(data, "foliage", m, field, stat, count=not digits) for m in (method, "V3")]
            if field.startswith("steps_new") and values[1]:
                raise ValueError("V3 kendi karşılaştırmasında yeni adım üretemez")
            yield comparison(*values, digits)

    cameras = table("Kamera hareketi ve duruş", ("Koşu", "RGB", "Değişim", "Duruş",
                    "Duruş kaybı / 32", "5×5 tepe", "Yeni adım"), CAMERA, camera_cells)
    plants = table("İnce nesne ve duvar", ("İlk açılma", "Hale", "Açık duvar", "Kayıp / 64",
                   "Duruş", "Kayıp / 64", "Yeni adım", "Tepe"), PLANTS, plant_cells)

    peak = max(CAMERA[1:], key=lambda m: metric(data, "camera", m, "degraded/stop", "temporal_patch", "max"))
    patch = data["camera"][peak]["degraded/stop"]["temporal_patch"]
    case = patch.get("case")
    if not isinstance(case, str) or not case:
        raise ValueError("En yüksek yama hatasının koşulu eksik")
    zero = sum(metric(data, "foliage", m, "reveal_mae", "worse", count=True) == 0 for m in SECOND)
    lost = sum(data["foliage"][m]["never_mae"]["worse"] == 64 for m in SECOND)

    return f"""
<section id="ek-deneyler" style="margin-top:42px">
<div class="eyebrow">3,00 · Ek CPU deneyleri</div>
<h2 style="margin:8px 0 12px">Hareket durunca ne değişti?</h2>
<p>Flux, Orient, Split ve Equal için iki sonuç öne çıktı. İlk açılma hatası hiçbir koşulda V3’ü aşmayan
yöntem sayısı <strong>{zero}/4</strong>. Hiç örtülmeyen duvarda 64 koşulun tamamında V3’ten daha yüksek
hata verenlerin sayısı <strong>{lost}/4</strong>.</p>
<p class="small hint">Bu bölümde karşılaştırma hep V3 ile yapılır. Turuncu artışı, yeşil azalışı gösterir.
Sayılar RGB kodu veya olay sayısıdır. Deneyler gerçek ağ, oyun ya da donanım süresi ölçmez.</p>
<details>
<summary>Kamera · 43.200 kare, doğru ve kusurlu hareket vektörleri</summary>
<p>Üç ayrı koşuda aynı 43.200 kare işlendi. Her koşuda on yöntem sınandı. İlk altı yöntemin sonuçları üç koşuda da eşleşti.
32 koşul, iki çözünürlük (48×27, 80×45), dört hız (30, 45, 60, 90 Hz), iki vekil ve iki başlangıç fazından oluşur.
12 saniyelik yol önce doğru, ardından geçmiş sıfırlanmadan kusurlu vektörlerle tekrarlanır.
İkinci geçişte bazı vektörler silinir, geciktirilir, küçültülür veya yuvarlanır. Güven tam kalır.</p>
<p class="small"><strong>Her çift doğru / kusurlu sırasındadır.</strong> RGB hatasının hedefi, aynı kareye üç kez uygulanan vekilin çıktısıdır.
Değişim, gerçek hareketle hizalanan ardışık hataların farkıdır. İlk üç hata sütunu, 32 koşulda hesaplanan RMS değerlerinin ortalamasını verir.
Duruş sütunu yalnız durduktan sonraki değişimi, kayıp sütunu bu değerin V3’ü aştığı koşul sayısını gösterir.</p>
{cameras}
<p class="small">5×5 tepe, duruşta yama içindeki ortalama hata değişiminin en büyük RGB RMS değeridir.
Kusurlu vektörlerle V3’ün en yüksek değeri {number(data['camera']['V3']['degraded/stop']['temporal_patch']['max'], 2)} koddu.
Diğer yöntemler arasında en yüksek değer {peak.capitalize()} için {number(patch['max'], 2)} koddu
(<code>{escape(case)}</code>, çözünürlük / Hz / vekil / faz).
Yeni adım, duruşta giriş aynı ve V3’te R−G ve B−G sabitken FP16 → RGB8 sonrası R−G veya B−G’de bir kodu aşan değişimlerin toplamıdır.
Her geçişin ilk 0,2 saniyesi ile sahne kesimindeki zaman farkı ölçüm dışıdır.</p>
</details>
<details>
<summary>İnce teller ve yapraklar · 64 koşul, 2.496 kare</summary>
<p>İki şekil, iki koyu duvar, dört hız, iki vekil ve iki başlangıç fazı kullanıldı.
Nesne durduktan sonra hareketine devam etti. Hareket vektörü sıfır, güven tamdı.
Her yöntem için nesneli ve boş duvar arasındaki FP16 → RGB8 farkının mutlak ortalaması ölçüldü.</p>
{plants}
<p class="small">İlk açılma, örtülü pikselin yeniden göründüğü ilk karedir. Hale, nesnenin 5×5 çevresindeki açık pikselleri kapsar.
Açık duvar hiçbir zaman örtülmeyen merkezleri, duruş ise bekleme sırasında haleyi ölçer.
Her kayıp sütunu hemen solundaki ölçünün V3’ü aştığı koşulları sayar. Bölgeler örtüşebilir.
Yeni adım, art arda iki karede açık kalan merkezlerde V3’ün renk farkı sabitken adayın renk farkının bir kodu aşan değişimidir.
Tepe bu yeni adımların en büyüğüdür.</p>
</details>
</section>"""


def returning_section(data):
    methods=('V3','shield','flux','reclaim','settle','hinge','balance')
    def cells(method):
        for k,field in [('trail','avg'),('fluct','avg'),('peak','avg'),('age2','worse'),
                        ('age3plus','worse'),('new_step','total'),('new_area','total')]:
            pair=[metric(data,'returning',m,k,field,count=field!='avg')for m in [method,'V3']]
            if field=='worse' and (pair[1]!=0 or pair[0]>192):raise ValueError(k)
            yield comparison(*pair,4 if field=='avg' else 0)
    block=table('Aynı duvarın yeniden açılması',('İz','Değişim','Ortalama tepe','2. kare kaybı / 192',
                '3–6. kare kaybı / 192','Yeni adım','Yeni alan'),methods,cells)
    return f"""
<section id="donus" style="margin:36px 0">
<div class="eyebrow">Ayrı CPU sınavı · 64 akış · 192 açılma</div>
<h2 style="margin:10px 0 12px">İz azalıyor, üçüncü karede kalıntı var.</h2>
<p>İki opak nesne aynı duvarı üç kez kapatıp açtı. İlk nesne son geçişte ters yönde hareket etti.
Her konum 1/15 veya 6/15 saniye kapalı kaldı. Settle, V3’e göre ilk üç karedeki ortalama izi
192 açılmanın hiçbirinde artırmadı. Yine de 130 açılmada üçüncü karede iz bıraktı. Dördüncü, beşinci ve altıncı karelerde fark sıfırdı.</p>
{block}
<p class="small">Bu bölümde karşılaştırma hep V3 ile yapılır. İlk üç sütun RGB8 hatalarının açılma başına
ortalamalarıdır. Kayıp sütunları V3’ten daha yüksek hata olan açılmaları sayar. Yeni adım için ardışık iki
karede V3 hatası aynı kalırken adayın değişimi bir kodu geçmelidir. Yeni alan, V3 iki kodu aşmazken adayın aştığı
gözlemleri sayar. Aynı yüzey üzerindeki tekrarlar ayrı oyun kayıtları sayılmaz.</p>
</section>"""

def opening_section(data):
    candidates=('joint','radial','collar','rebuild')
    alt=data['disabled']
    if tuple(alt)!=candidates:raise ValueError('Eksik geçmiş kontrolü')
    methods=tuple(data['diagonal'])
    def cells(name):
        for k in ('trail','first','fluctuation','stopped','uncovered','new','v3_stable_peak'):
            entry=data['diagonal'][name][k]
            n=entry['value']
            ref=data['diagonal']['V3'][k]['value']
            if n<0 or not math.isfinite(n) or len(entry['losses'])>8:raise ValueError(k)
            yield comparison(n,ref,0 if k in ('new','v3_stable_peak') else 5)
    block=table('Eğik nesne, iki vekil ve dört koşul',
                ('İz','İlk kare','Dalgalanma','Duruş','Henüz örtülmedi','Yeni adım','En büyük adım'),methods,cells)
    detail=', '.join(f'{n.capitalize()} {alt[n]["count"]}'for n in candidates)
    return f"""
<section id="egik" style="margin:36px 0">
<div class="eyebrow">Yerel yazılımsal Vulkan · 8 koşul · İki oynatmada toplam 3.072 kare</div>
<h2 style="margin:10px 0 12px">Geçmişi olmayan yüzeyde ne oluyor?</h2>
<p>İlk denetimde düz koyu duvarın yeniden göründüğü 93.170 piksel örneğinin hiçbirinde
Settle’ın geçmiş koşulu sağlanmadı. Dört yeni aday bu durumda iki güncel artıştan eksik katkıyı tahmin ediyor.
CPU’daki çizgi ve 48 açılma deneyinde yeni yüzey işareti sıfır kaldığı için bu terim çalışmıyor.</p>
<p>Burada ince yarıkları olan eğik bir nesne çapraz ilerliyor, duruyor ve geri dönüyor.
İki dokuda hem doğru hem kısmen eksik hareket vektörleri ile aynı sahnenin nesnesiz hali karşılaştırıldı.</p>
{block}
<p class="small">İlk beş sütun kanal başına 8 bit kod cinsinden koşul ortalamalarıdır. İz, açılan yüzeyin ilk üç karesini kapsar.
Duruşta ve hareket sırasında dalgalanma, nesneli ve nesnesiz çıktı farkının zamandaki değişimidir.
V3’te R−G ve B−G sabitken bir kodu aşan olaylar toplanır. Son sütun aynı maskede görülen en büyük adımdır.
Bu yerel deney GitHub Actions toplamının dışında. Her satır V3 ile karşılaştırılıyor.</p>
<p class="small">Ayrı sayısal kontrolde geçmiş devre dışıyken aday başına 1.337.976 ek kanal sınandı.
FP16 sonrası RGB8 fark sayıları sırasıyla {detail}. Bu sayılar ana tablodaki geçerli geçmiş denetimine eklenmedi.</p>
</section>"""

def total_section(data):
    methods=('netgain','potential','bend','combined')
    def cells(name):
        r=data['splitprobe'][name]
        for k,col in [('redistribute','raw_changed'),('slot_and_gap','raw_changed'),
                      ('same_code','new'),('same_code','peak'),('common','new'),('common','peak')]:
            yield number(r[k][col],0)
    block=table('Faz ayrımı ve yuvarlamanın etkisi',('Pay değişti','Faz ve güven değişti',
                'Aynı RGB8 kodu','Tepe','Ortak değişim','Tepe'),methods,cells)
    rows=data['transitions']['radial']['all']
    return f"""
<section id="toplam" style="margin:36px 0">
<div class="eyebrow">3,00 · Sayısal deney · Yazılımsal Vulkan</div>
<h2 style="margin:10px 0 12px">Ara katkılar farklıysa renk ne zaman değişiyor?</h2>
<p>Eğik nesne deneyinde Radial’ın {number(rows[1]+rows[3],0)} yeni adımının
{number(rows[1],0)}’inde son düzeltmeye giren görüntüdeki renk değişimi en fazla bir koddu.
Bunun üzerine dört adayda yalnız giriş rengini ve iki aşamanın toplamını kullandık.</p>
{block}
<p class="small">İlk iki sütun, ham toplam sabitken 65.536 çiftte değişen çıkış sayısıdır.
Diğer sütunlar R−G veya B−G farkının bir koddan fazla değiştiği çiftleri ve en büyük adımı gösterir.
Önce 65.536 çiftte toplamın RGB8 kodu eşit kalacak şekilde kesirleri değiştirdik.
Son olarak üç kanala aynı değeri ekledik ve iki renk farkı sabit kalan 40.479 çifti saydık.
Bunlar yapay girişlerdir. Gerçek bir oyun sahnesindeki görülme sıklığını ölçmez.</p>
<details><summary>Tek bir pikselde üç kodluk adım nasıl oluştu?</summary>
<p>Netgain için 2.330 numaralı örnekte iki toplam da 8 bite yuvarlandığında (1, 34, 20) oldu.
Kesirler hesaba girince çıktı birinde (3, 37, 23), diğerinde (1, 38, 23) oldu.
R−G farkı −34’ten −37’ye geçti. İkinci örnekte siyaha kalan uzaklık kırmızıdaki artışı sınırladı.
Sınır burada adımı büyüttü. Aynı adayda gözlenen 5.863 olayın 5.738’inde ise bu sınırın etkisi yoktu.</p></details>
</section>"""
