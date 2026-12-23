# Seviye eşleme: 2.1.16 "Ton ve renk eşleme"

**Bu kural üründen çıktı.** Yerine [ton-esleme](../ton-esleme/SINAV.md) geçti. Bütün karede tek bir ortak kayma aradığı için gerçek oyun karelerinde neredeyse hiç çalışmıyordu. Bu klasördeki WARP ve kabul sınavları eski gölgelendiriciyi okur; çalıştırmak için `470134b9` kaydını kullan. Yeni sınav yalnız sahnelerini ve 10 bitlik paketini buradan alır (`warp216.py`, `warp10_216.py`).

[Güncel yöntem ve kabul testleri](../../../evidence/2.1.16/renk-ayrinti.md) tek bir ortak RGB kaymasını sınar. Bu sayfadaki yerel ızgara ve geçmiş kare karışımı araştırma kaydıdır. Güncel CPU karşılığı `gpu_ref.integer_match` işlevidir.

**İlk adayın tarihsel durumu (19 Aralık 2026)** 2.1.16 adayında ürüne girdi: `GoruntuKoruma.h` bayrak 2048, menüde "Ton ve renk eşleme", varsayılan kapalı. Aşağıdaki [2.1.16 bölümü](#2116-ürüne-alındı-ton-ve-renk-eşleme) neden ve nasıl olduğunu anlatır. 18 Aralık'taki "yayımlanmadı" kararı ve gerekçesi kayıt olarak altta duruyor.

Depo sahibinin kuralı: "Gerçekten fark edecek, görüntüyü iyileştirecekse çıkar; öyle olmazsa çıkarma, araştırmaları GitHub'a kaydet."

Aşağıdaki karşılaştırmalar gerçek oyun çıktısı üzerinde değil, simülasyonda yapıldı. Fiziksel GPU yok; GPU süresi ölçülmedi.

## Sorun: 2.1.15'te ekrana giden görüntü ile oyunun kendi karesi arasındaki fark

Kaynak: 18 Aralık 2026 LemmySDR satırları ([oyun analizi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ana/evidence/2.1.15/oyun-analizi/README.md)). Koruma açık: adaptif siyah, açık renk, halo, zamansal, dither.

| Oyun, bölge | Kaynak → ekrana giden (0–255) | Algısal parlaklık farkı (ΔL\*) |
|---|---:|---:|
| World at War, siyah taban (siyahı ~23 olan sahneler) | −3 … −7 kod | ~−2,3 (−5 kodda) |
| World at War, gölge ortalaması (≤ 32) | 24,05 → 23,43 | −0,3 |
| World at War, parlak bölgeler (≥ 192, az örnek) | 212,6 → 206,2 | −2,3 |
| Call of Duty 2, gölge ortalaması | 14,99 → 16,08 | +0,4 |
| Call of Duty 2, orta tonlar (ortalama) | 97,2 → 92,4 | −2,0 |
| Call of Duty 2, orta tonlar (durağan sahne) | 103,1 → 91,9 | −4,6 |
| Call of Duty 2, parlak bölgeler (az örnek) | 212,4 → 202,2 | −3,7 |
| Call of Duty 2, doygunluk (OKLab C) | 0,01019 → 0,00897 | mutlak fark 0,0012 |

Bunlar, bir düzeltmenin en fazla ne kazandırabileceğinin üst sınırıdır: fark tamamen kapansa bile kazanç bu kadardır.

## Yöntem: bilateral ızgara ile seviye eşleme

1. Kare, 32×32 piksellik (1440p) karolara ve oyun karesinin OKLab L değerine göre 16 parlaklık dilimine bölünür.
2. Her hücrede oyun karesi ile NR cevabı arasındaki OKLab farkı (L, a, b) toplanır.
   - Her örnek, oyun karesinin o noktadaki düzlüğüne göre ağırlık alır: 3×3 L aralığı 0,02'nin altındaysa tam, 0,06'nın üstündeyse sıfır.
   - V7'de istatistikten önce iki görüntüye 5×5 kutu yumuşatma uygulanır. Böylece NR'nin eklediği ince ayrıntı (yerel ortalaması sıfır) farka karışmaz.
3. Her piksel kendi konumunda ve kendi L değerinde ızgarayı üç doğrusal ağırlıkla okur. Az örnekli hücreler `prior = 2` ile sıfıra çekilir.
4. Çıkış = NR cevabı (OKLab) + okunan fark.

Yöntem ton kaymasını iki yönde de düzeltir: World at War'daki koyulaşmayı da Call of Duty 2'deki açılmayı da. Renk tonu hücre içinde aynı olduğu sürece doygunluk kaybını da düzeltir.

## Dosyalar

- `sim.py`, işlemci karşılıkları:
  - Yapay NR modeli (`nr_model`): World at War satırlarına göre ayarlandı. Siyah taban, parlaklar, orta tonlar, bölgesel kayma, doygunluk, ton açısı ve NR ayrıntısı (yarıçap 2 keskinleştirme) içerir.
  - 2.1.15 korumasının kopyası (`guard215`): bayrak 128 (yalnız uzamsal kısım, ReduceHalo yok), 512, 1024 (kafes araması yok) ve 2.
  - LemmySDR ölçeri (`meter`): `PassiveSdr.h` ile aynı örnekleme.
  - Seviye eşleme (`level_match`).
  - Ayrıntı ölçüsü (`detail_kept2`): NR'nin bilinçli eklediği ayrıntının (keskinleştirme terimi) düzeltmeden sonra kalan oranı.
- `sahneler.py`: 11 Aralık World at War yakalamasından (`Lemmylevni-Kareler.7z`; oyun karesi olduğu için depoda değil) 1280×720 sahneler: iç mekân, sis (siyah ~24), gökyüzü + dış mekân. Ayrıca Call of Duty 2 benzeri gri, sıcak tonlu sürümleri.
- `karsilastir.py <Kareler klasörü>`: aşağıdaki tabloların hepsini üretir (iki çekirdekte ~3 dk).
- 2.1.16:
  - `gpu_ref.py`: ürün gölgelendiricisinin (`GoruntuKoruma.h` Grid, Cells ve Apply'daki eşleme) birebir CPU karşılığı; yalnız numpy.
  - `warp216.py`: CI testi; ürün başlığını WARP'ta `gpu_ref.py` ile karşılaştırır (Windows, MSVC).
  - `degerlendir216.py <Kareler klasörü>`: 2.1.16 bölümündeki 1440p ve kamera hareketi tabloları (iki çekirdekte ~60 dk).

Kalibrasyon: sis sahnesinde 2.1.15 koruma kopyası siyah tabanı −8 → −3, gölgeyi −2,08 → −0,90 getiriyor. Oyunda World at War'da −8 → −4 ve −1,48 → −0,62 ölçülmüştü.

## Simülasyon sonuçları (1280×720; karo 16 = 1440p'de 32)

Sütunlar: oyun karesine göre fark. "NR ayrıntısı" = NR'nin eklediği ayrıntının kalan oranı (1 = tamamı).

**World at War benzeri NR (siyahları ezen, parlakları kısan, doygunluğu +%10 artıran)**

| Sahne | Yöntem | p0.1 | Gölge | Orta | Parlak | Doygunluk | dE | NR ayrıntısı |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Sis | Ham NR | −8 | −2,08 | −0,08 | 0 | +%9,4 | 0,0076 | 1 |
| | 2.1.15 koruma | −3 | −0,90 | −0,03 | 0 | +%9,3 | 0,0045 | 0,773 |
| | Seviye eşleme V7 | −2 | −0,30 | +0,13 | 0 | −%0,1 | 0,0029 | 0,959 |
| | V7 + 2.1.15 koruma | −1 | −0,22 | +0,10 | 0 | %0 | 0,0025 | 0,844 |
| Gökyüzü + dış | Ham NR | −12 | −5,08 | −0,05 | −5,51 | +%8,9 | 0,0207 | 1 |
| | 2.1.15 koruma | −11 | −2,86 | −0,07 | −1,39 | +%8,8 | 0,0147 | 0,953 |
| | Seviye eşleme V7 | −9 | −2,13 | −0,01 | −0,05 | +%1,4 | 0,0054 | 0,928 |
| İç mekân | Ham NR | −3 | −1,53 | −1,54 | (HUD) | +%7,2 | 0,0164 | 1 |
| | 2.1.15 koruma | −3 | −1,11 | −1,26 | | +%7,0 | 0,0131 | 0,886 |
| | Seviye eşleme V7 | −3 | −1,05 | −0,02 | | +%1,2 | 0,0117 | 0,940 |

**Call of Duty 2 benzeri NR (gölgeleri açan, orta tonları ve parlakları koyulaştıran, doygunluğu −%15 azaltan)**

| Sahne | Yöntem | p0.1 | Gölge | Orta | Parlak | Doygunluk | dE | NR ayrıntısı |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Sis | Ham NR | +4 | +3,08 | +0,95 | 0 | −%14,4 | 0,0105 | 1 |
| | 2.1.15 koruma | +1 | +1,30 | +0,30 | 0 | −%11,9 | 0,0054 | 0,750 |
| | Seviye eşleme V7 | 0 | +0,09 | −0,04 | 0 | −%0,2 | 0,0016 | 0,957 |
| Gri gökyüzü + dış | Ham NR | −1 | +2,73 | −3,96 | −12,71 | −%18,7 | 0,0278 | 1 |
| | 2.1.15 koruma | 0 | +1,07 | −3,83 | −5,40 | −%14,0 | 0,0172 | 0,965 |
| | Seviye eşleme V7 | −2 | −0,18 | −0,52 | −0,15 | −%1,4 | 0,0039 | 0,922 |
| Gri iç mekân | Ham NR | −3 | +0,21 | −3,48 | (HUD) | −%17,3 | 0,0171 | 1 |
| | 2.1.15 koruma | −2 | −0,19 | −3,10 | | −%13,9 | 0,0141 | 0,908 |
| | Seviye eşleme V7 | −3 | −0,74 | −0,63 | | −%2,8 | 0,0080 | 0,940 |

İç mekân sahnesinin parlak bölgesi yalnız HUD yazısından oluşuyor. Oradaki +28/+40, NR'nin yazı kenarındaki keskinleştirmesi; hiçbir yöntem değiştirmiyor.

Diğer denemeler:
- V1: düzlük ağırlığı yok, piksel istatistiği. En iyi ton, ama ayrıntı 0,55–0,58. Reddedildi.
- V2: 4×4 kutu istatistiği. Ayrıntı 0,92, ama siyah tabanı zayıf düzeltiyor.
- V4: yumuşatmasız. Tonu V7'den biraz daha iyi düzeltiyor, ayrıntı 0,887–0,927.
- 32 dilim ya da `prior = 0,5`: belirgin değişiklik yok.
- Adım-2 örnekleme ve 32 piksellik karo (GPU planı; 3×3 yumuşatmayla denendi): tam örneklemeye yakın, gölgede en fazla 0,4 kod daha az düzeltme.

## Görünürlük değerlendirmesi

- Yan yana duran iki düz yamada fark edilebilen en küçük parlaklık farkı yaklaşık 1 ΔL\*. Oyunda olduğu gibi art arda bakılan görüntülerde bu eşik 2–3 ΔL\* ve üstüne çıkar.
- Ortalama farklar (gölge −0,3/+0,4; CoD2 orta ton −2,0) normal oynayışta görünmez. En büyükleri (CoD2 durağan sahnede orta ton −4,6, parlak −3,7, WaW siyah tabanı −2,3) ancak NR'yi açıp kapatarak doğrudan karşılaştırınca görülebilir. Parlak bölgeler örneklerin ~%1'i.
- Call of Duty 2'deki doygunluk kaybı oran olarak büyük (−%12), ama oyun neredeyse gri olduğu için mutlak fark 0,0012 OKLab. Görünür değil. Ton açısı (12°) da bu düşük doygunlukta güvenilir değil.

## Karar: 2.1.16 yayımlanmadı

1. **Kazancın üst sınırı küçük.** Fark tamamen kapansa bile çoğu yerde görünürlük eşiğinin altında; görünür olabilecek yerler yalnız açıp kapatarak karşılaştırmada.
2. **Kanıt yalnız simülasyon.** Gerçek NR cevabı ile oyun karesinin birebir hizalı çiftleri yok: 11 Aralık yakalamasında NR çıktısı yok. Bugünkü kaynakta `olcum.py`'nin beklediği `giris/nr/cikis` kaydını yapan kod da yok. Yapay NR'nin gerçek NR'yi ne kadar temsil ettiği bilinmiyor.
3. **Bedeli var.** Simülasyonda NR'nin eklediği ayrıntının %4–8'ini geri alıyor. Görüntü kalitesinden ödün verilmemesi kuralına göre bu, kazanç kanıtlanmadan kabul edilemez.
4. **GPU payı dar.** Call of Duty 2'de NR karenin %72–80'ini alıyor (9,95–11,2 ms / 13,9 ms), pay ~2,7 ms. Ek geçişin süresi ölçülmedi.
5. **Mevcut korumayla üst üste kullanılırsa** ayrıntı 0,84–0,89'a düşüyor. Açılırsa adaptif siyah ve açık renk adımlarının yerini alması gerekir.

## Kararı neyin değiştirebileceği

- **Gerçek kare çiftleri.** Aynı yerde, hareket etmeden, NR kapalı ve açık iki ekran görüntüsü: Neural Rendering kısayolu ve Screenshot kısayolu ile, INI'ye dokunmadan.
  - Bu çiftlerde `level_match` doğrudan gerçek NR çıktısına uygulanabilir: NR kapalı = oyun karesi, NR açık = cevap.
  - Gerçek karelerde kalan fark birden fazla sahnede 3 ΔL\*'nin üstündeyse ve ayrıntının en az %95'i kalıyorsa, uygulamaya değer.
- **Ayrı bir bulgu (doğrulanmadı).** Simülasyonda 2.1.15 korumasının kendisi sisli, düz sahnede NR ayrıntısının %23–25'ini geri alıyor (0,750–0,773). Kopya eksik (ReduceHalo ve 1024 kafes araması yok), oyunda ölçülmedi. Gerçek kare çiftleriyle bu da sınanabilir.

## Uygulanırsa GPU planı (yazılmadı)

- Izgara geçişi:
  - 1440p'de 32×32 karo başına bir iş grubu, adım-2 örnek.
  - Groupshared tamsayı toplamları, 16 dilim × (ağırlık + 3 fark).
  - Izgara 80×45×16×4 değer, ~0,9 MB (float32).
- Uygulama geçişi:
  - Piksel başına 8 ızgara okuması ve iki OKLab dönüşümü.
  - Mevcut `GoruntuKoruma` gölgelendiricisinin içinde yeni bir bayrak olarak; bu bayrak açıkken 512/1024 atlanır.
- Ayar varsayılan kapalı, menüde açılır. Kapalıyken çıktı 2.1.15 ile bit bit aynı olmalı. WARP'ta `sim.level_match` ile karşılaştırma.

## 2.1.16: ürüne alındı (ton ve renk eşleme)

### Karar neden değişti

- Depo sahibi 19 Aralık'ta görüntüyü düzeltecek işe başlanmasını ve birbirine yakın özelliklerden en işe yarayanın kalmasını istedi. Menüde aynı işi yapan dört ayar vardı: Ton sadakati, Renk sadakati (2.1, 16 piksellik bloklar), Sahneye göre siyah, Parlak renk (2.1.3+).
- 18 Aralık'taki değerlendirme 720p'deydi ve eski sadakat ayarlarını hiç karşılaştırmamıştı. Bu kez 1440p'de, oyunun çözünürlüğünde, GPU'ya giden algoritmanın birebir CPU karşılığıyla (`gpu_ref.py`) yapıldı. NR ayrıntısının kaybı 720p'deki %4–8'den %1–2'ye indi; ayrıntı aynı piksel ölçeğinde, ölçüm penceresi ise 10×10 piksel.
- Kamera hareketinde kararlılık ilk kez ölçüldü (aşağıda). Yumuşatmasız sürüm ve eski sadakat hareket ederken belirgin kayıyordu; yumuşatma eklendi.
- Ürünün kendisi seçim yaptırıyor: varsayılan %0 (kapalı, 2.1.15 ile aynı görüntü), güç %0–100.

### GPU yöntemi (V7'den farkları)

- İstatistik yarım çözünürlükte: örnek = 2×2 doğrusal ortalama, değeri 5×5 yarım çözünürlük komşuluğunun ortalaması (10×10 piksel). Düzlük ağırlığı yarım çözünürlük OKLab L'sinin 3×3 aralığından (.02–.06). Karo 32 piksel (16×16 örnek), 16 seviye, toplamlar tamsayı (2^-20): sonuç iş parçacığı sırasından bağımsız.
- Hücreler: her karonun toplamı 3×3 komşu karoyla toplanır, sonra önceki karenin hücreleriyle yarı yarıya karışır (ilk kare, sahne kesimi, geçersizleştirme, boyut değişimi ve eşlemesiz kareden sonra baştan). Seyrek hücreler 8 sahte örnekle sıfıra çekilir (V7'de 2).
- Gösterilen kare her zaman o anki karedir; yalnız düzeltmenin istatistiği ortalanır. Gecikme eklemez.
- Piksel kendi konumunda ve kendi OKLab L'sinde hücreleri üç doğrusal okur; düzeltme × güç NR'nin cevabına OKLab'da eklenir. HUD korumasının geri verdiği piksel oyunun değerini korur.
- Açıkken eski siyah ve parlak adımları çalışmaz (yerini alır). Hale, zamansal ve dither aynen kalır.
- Çalıştığı yer: eski sahne seçenekleriyle aynı (`ScenePath::Allowed`): yükseltmesiz NR, 8 bit SDR, çift yönlü Frame Reuse'un gecikmiş kare gösterebildiği durum hariç.

### 1440p sonuçları (`degerlendir216.py`)

Simülasyon: 11 Aralık World at War karesi (2560×1440) ve ondan türetilen sahneler, `sim.nr_model` ile yapay NR. Sütunlar oyun karesine göre fark, 0–255. "NR ayrıntısı" = NR'nin eklediği ayrıntının kalan oranı.

**World at War benzeri NR**

| Sahne | Yöntem | p0.1 | Gölge | Orta | Parlak | Doygunluk | dE | NR ayrıntısı |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Sis | Ham NR | −8 | −2,16 | −0,13 | 0 | +%9,4 | 0,0074 | 1 |
| | 2.1.15 siyah + parlak | −3 | −0,90 | −0,11 | 0 | +%9,3 | 0,0042 | 0,766 |
| | Eski ton + renk sadakati | −1 | −0,16 | +0,08 | 0 | +%0,2 | 0,0021 | 0,996 |
| | **Ton ve renk eşleme %100** | −2 | −0,30 | +0,15 | 0 | %0,0 | 0,0027 | 0,991 |
| | Ton ve renk eşleme %50 | −5 | −1,24 | +0,01 | 0 | +%4,6 | 0,0045 | 0,996 |
| Gökyüzü + dış | Ham NR | −11 | −5,13 | −0,96 | −2,69 | +%8,5 | 0,0156 | 1 |
| | 2.1.15 siyah + parlak | −10 | −2,55 | −0,75 | +0,01 | +%8,5 | 0,0112 | 0,969 |
| | Eski ton + renk sadakati | −8 | −1,40 | +0,11 | −0,01 | +%1,5 | 0,0040 | 0,989 |
| | **Ton ve renk eşleme %100** | −9 | −1,71 | −0,09 | −0,03 | +%1,1 | 0,0047 | 0,981 |
| İç mekân | Ham NR | −3 | −1,63 | −1,80 | +14,49 (HUD) | +%7,1 | 0,0148 | 1 |
| | 2.1.15 siyah + parlak | −3 | −1,03 | −1,47 | +14,49 | +%6,9 | 0,0114 | 0,907 |
| | Eski ton + renk sadakati | −3 | −0,49 | +0,53 | **+16,05** | +%1,5 | 0,0093 | 0,979 |
| | **Ton ve renk eşleme %100** | −3 | −0,86 | −0,15 | +14,49 | +%0,8 | 0,0100 | 0,982 |

**Call of Duty 2 benzeri NR**

| Sahne | Yöntem | p0.1 | Gölge | Orta | Parlak | Doygunluk | dE | NR ayrıntısı |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Sis | Ham NR | +4 | +2,99 | +0,90 | 0 | −%14,4 | 0,0102 | 1 |
| | 2.1.15 siyah + parlak | +1 | +1,24 | +0,27 | 0 | −%11,8 | 0,0053 | 0,745 |
| | Eski ton + renk sadakati | 0 | +0,07 | −0,05 | 0 | %0,0 | 0,0013 | 0,996 |
| | **Ton ve renk eşleme %100** | +1 | +0,23 | −0,15 | 0 | −%0,2 | 0,0023 | 0,991 |
| Gri gökyüzü + dış | Ham NR | −2 | +2,45 | −4,82 | −10,96 | −%19,2 | 0,0264 | 1 |
| | 2.1.15 siyah + parlak | −1 | +0,98 | −4,50 | −4,07 | −%14,1 | 0,0164 | 0,981 |
| | Eski ton + renk sadakati | 0 | +0,59 | −0,02 | −0,01 | %0,0 | 0,0032 | 0,990 |
| | **Ton ve renk eşleme %100** | 0 | +0,57 | −0,52 | −0,08 | −%1,1 | 0,0041 | 0,980 |
| Gri iç mekân | Ham NR | −3 | +0,12 | −3,69 | +20,23 (HUD) | −%17,5 | 0,0161 | 1 |
| | 2.1.15 siyah + parlak | −3 | −0,15 | −3,28 | +20,23 | −%13,5 | 0,0133 | 0,942 |
| | Eski ton + renk sadakati | −3 | −0,20 | +0,25 | **+26,14** | +%0,1 | 0,0062 | 0,985 |
| | **Ton ve renk eşleme %100** | −3 | −0,56 | −0,62 | +20,23 | −%1,9 | 0,0073 | 0,986 |

### Kamera hareketi (`degerlendir216.py`, kare başına 3 piksel sağa, 1 aşağı)

Düzeltmenin ardışık kareler arasındaki değişimi, içeriğin gittiği yerde ölçüldü (kod, RGB'nin en büyüğü). NR'nin ekrana sabit bölgesel alanları kapalı; ideal değer 0.

| Sahne | Yöntem | Ortalama | p99 | p99,9 | En büyük |
|---|---|---:|---:|---:|---:|
| İç mekân | Eski ton + renk sadakati | 0,267 | 2,292 | 6,806 | 18,26 |
| | Eşleme, yumuşatmasız (prior 2) | 0,125 | 1,448 | 4,115 | 21,55 |
| | **Ton ve renk eşleme (2.1.16)** | 0,032 | 0,388 | 1,037 | 4,28 |
| Gökyüzü + dış | Eski ton + renk sadakati | 0,130 | 1,174 | 5,641 | 33,27 |
| | Eşleme, yumuşatmasız (prior 2) | 0,061 | 0,684 | 2,432 | 25,94 |
| | **Ton ve renk eşleme (2.1.16)** | 0,018 | 0,177 | 0,655 | 4,67 |
| Gri gökyüzü + dış | Eski ton + renk sadakati | 0,124 | 0,956 | 1,963 | 7,04 |
| | Eşleme, yumuşatmasız (prior 2) | 0,082 | 0,949 | 2,748 | 10,46 |
| | **Ton ve renk eşleme (2.1.16)** | 0,024 | 0,221 | 0,785 | 5,81 |

### Sonuç

- **Ton ve renk eşleme** siyah tabanı, gölgeyi, orta tonları, parlakları ve doygunluğu oyuna 2.1.15 korumasından çok daha yakın getiriyor, NR ayrıntısının %98–99'unu bırakıyor ve hareket ederken düzeltmesi neredeyse sabit kalıyor.
- **Eski ton + renk sadakati** durağan karede biraz daha iyi sayılar verdi. Ama koyu zemin üstündeki küçük parlak ayrıntıyı (HUD yazısı) +1,6 ile +5,9 kod parlatıyor: blok ortalaması uymayınca piksel yakındaki koyu bölgenin düzeltmesini alıyor. Ayrıca hareket ederken 4–8 kat daha çok kayıyor. Bu yüzden menüden kaldırıldı; kayıtlı değeri eşlemeye taşınıyor.
- **2.1.15 siyah + parlak** yalnız koyu ve parlak düz yüzeylerde çalışıyor, orta tonlara ve renge dokunmuyor ve sisli düz sahnede NR ayrıntısının ~%23–25'ini siliyor. Kaldırıldı; açık olan kayıt %100 eşlemeye taşınıyor.
- Önceki profillerin ayrı ton ve renk değerleri, tam aralıklı 10 bit SDR’de uygun bir kare gelirse hâlâ kullanılır. Yeni eşleme yalnız 8 bitte çalışır. [Geçiş ve geri dönüş kuralları](../../../evidence/2.1.16/profil.md).

### Doğrulama ve sınırlar

[Performans testleri](../../../evidence/2.1.16/performans.md) için `warp216.py` ayrıca `0ec005974e906bce3d1b3566ca3c0e9a44d7ff1f` başlığını Git geçmişinden alır. Eski ve yeni çıktılar için tolerans sıfırdır. [stress216.py](stress216.py) aynı giriş, zıt yönlü düzeltme ve yerel hata dağılımını CPU'da sınar.

- Gölgelendirici DXC ile SPIR-V'ye derlenip yazılımsal Vulkan sürücüsünde (lavapipe, yerel) üç kayan karede `gpu_ref.level_match_sequence` ile karşılaştırıldı: en büyük fark 0,002 kod (643×367, 1919×1081, 2560×1440; %100 ve %60; başlangıç hücreleri NaN ile doluyken bile).
- [warp216.py](warp216.py) CI'da `renk-sahne (1440)` altında ürün başlığını D3D12 WARP'ta çalıştırıyor. %50 ve %100 eşleme ile 643×367 ve 2560×1440'ta dörder kare, 3840×2160'ta ikişer kare CPU referansıyla karşılaştırılır. Her RGB kanalında yerel bir FP16 adımı (küçük kayan nokta toleransıyla) ve en fazla 1/255 fark kabul edilir. Alfa korunmalıdır.
- İki sekiz karelik dizi, sürekli geçmiş ile 1, 8 ve 9 boş kareyi, sahne kesimini, geçmişin açıkça sıfırlanmasını, zamansal korumayı ve etkin alanın küçülüp büyümesini ayrı sınar. Eski sahne adımlarıyla bayt eşitliği ve hale açıkken sonlu çıktı kontrolleri küçük boyutta ve 1440p'de yapılır.
- Kapalıyken çıktı ve bütün ara tamponlar önceki koruma sürümleriyle bit bit aynı (mevcut `warp.py`, `guard214.py`, `guard215.py`).
- **Yapılmadı:** fiziksel GPU ölçümü (tahmin: 1440p'de kare başına 0,1–0,2 ms, ölçülmedi), gerçek NR çıktısıyla karşılaştırma, oyun içi test. NR modeli yapay; gerçek NR'nin dokulu koyu bölgelerde ve hızlı ışık değişiminde nasıl davrandığı bilinmiyor.
- Bilinen sınırlar: dokulu koyu bölgelerde (düz örnek az) düzeltme zayıf kalır; aynı karoda aynı parlaklıkta farklı renkli iki malzeme renk düzeltmesini paylaşır; ani ışık değişiminde hücreler bir iki kare geriden gelir.
