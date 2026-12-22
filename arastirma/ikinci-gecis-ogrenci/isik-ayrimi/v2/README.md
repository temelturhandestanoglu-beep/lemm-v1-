# Komşu 2 · hareket hataları ve renk izi

22 Aralık 2026 · Araştırma, güç 2,00 · Temel 2.1.17 Ekstrapolasyon

**Karar.** Komşu 2, önceki beş sorunlu örnekte eski renge kayan alanı azalttı. Sekiz yeni sahnede erken iz şiddeti Sade'ye göre %25,55 düştü. Ters yöndeki renk hatası 2,21 puan artarak bir puanlık sınırı aştı. Ekstrapolasyon ilk iki karenin şiddetinde sekiz sahnenin yedisinde önde. Komşu 2 kabul edilmedi. Ürün ve yayımlanmış sürüm değişmedi.

[Ön kayıt](KURAL.md) · [Bütün görüntü tabloları](TABLOLAR.md) · [Hareket ve sahne etkisi](HAREKET.md) · [Kenar deneyi](KENAR.md) · [Tekrarlama](TEKRAR.md)

## Sekiz yeni sahnenin sonucu

| Yöntem | Eski renk 1–2 | Ters renk 1–2 | Şiddet 1–2 | Şiddet 1–7 | Tam kare hatası | Renk hatası |
|---|---:|---:|---:|---:|---:|---:|
| Sade | %27,52 | %9,59 | 5,952 | 2,996 | 9,600 | 8,782 |
| İlk Komşu | %21,93 | %11,52 | 4,450 | 2,563 | 9,443 | 8,592 |
| Komşu 2 | %21,59 | %11,80 | 4,431 | 2,558 | 9,438 | 8,593 |
| Ekstrapolasyon | %18,15 | %9,31 | 3,309 | 2,544 | 10,805 | 8,829 |

Düşük daha iyi. İlk iki sütun, farklı geçmişlerden aynı görüntüye gelen eşlerde sabit kalan açılmış yüzeyin renk yönlerini ölçüyor. Bu yüzdeler bütün ekrana ait değil. Şiddet max(0, ΔE − 1) ortalaması. Tam kare ve renk hatası bağımsız iki Gerçek 2 hesabına göre 0–255 kod biriminde. Her sahne eşit ağırlıkta. İki geçiş sırası tek sahne sayıldı.

- Komşu 2 erken iz alanında 7/8 sahnede Sade'yi geçti, birinde eşit kaldı. Şiddette 7/8 iyileşme. Açılışta A ölçülünce alan %27,40 → %21,79, B ölçülünce %27,63 → %21,39. Nesnesiz ışık olaylarında 16.428 gözlemde Sade ile fark yok.
- İlk Komşu'ya ek kazanç küçük. Erken eski renk alanında yalnız 0,34 puan, şiddette 0,019. Yönsüz fark alanı Sade'de %45,50, Komşu 2'de %42,92. Ters renk, ilk karede %12,52 → %16,90. Eski renge giden piksellerdeki azalma, tek başına bu artışı anlatmıyor.
- İlk karede eski renk alanı Komşu 2'de %22,92, Ekstrapolasyon'da %26,81. İkinci karede %20,25 ve %9,49. Yönsüz şiddet ilk karede 4,641 ve 4,153, ikinci karede 4,221 ve 2,464. Ekstrapolasyon karşısında en belirgin açık ikinci kare.
- Tam karede Komşu 2 sekiz sahnenin tamamında Ekstrapolasyon'a göre Gerçek 2'ye yakın. Sade'ye karşı yalnız ikisinde kazanıyor. Ortalamadaki %1,69 düşüşü doygun iki sahne sağladı. 62 ve 66 çıkarılınca Sade'ye göre tam kare hatası %2,99, yerel kenar hatası %46,31 artıyor. İki sahne de puanda kaldı. Bu sonradan yapılan kontrol, kaliteyi her sahnede koruduğumuzu söylemeyi engelliyor.
- Nesneli ve nesnesiz eşlerde açılan ham şiddet 8,177 → 7,562. Aynı uzaklıktaki hiç kapanmamış kontrol 6,652 → 6,639. Bu farkı tek başına saf iz olarak yorumlamıyoruz.

## Daha önce kötü çıkan sahneler

| Dizi | Sade | Komşu | Komşu 2 | Yorum |
|---|---:|---:|---:|---|
| 26, siyah beyaz siluet | %1,79 | %14,41 | %1,23 | Önceki geri gidiş giderildi. Şiddet 0,844 → 0,614. |
| 27, renk kartı | %68,29 | %67,90 | %64,88 | Şiddet 9,487 → 8,547. Belirgin iz sürüyor. |
| 43, düşük kontrast | %0 | %0,014 | %0 | Yönsüz şiddet 0,029 ile Sade'nin 0,027 değerine yakın. |
| 45, doygun şerit | %52,81 | %40,81 | %39,95 | Şiddet 5,432 → 5,406. Ters renk artışı var. |
| 47, koyu yüzey | %1,42 | %1,81 | %1,26 | İlk Komşu'nun kaybı giderildi. |

Tablo ilk iki karedeki eski renk alanını gösterir. Bu 18 geliştirme dizisi ayar aranırken kullanıldı. [İlk deneme](pilot.csv) 45'te doygunluk düzeltmesinin alanı %7'ye indirirken ters rengi %81,31'e çıkardığını gösterdi. Bu seçeneği eledik. [İkinci deneme](pilot2.csv) sonrasında tek ekran kuralı ve sınırlar [569f064](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/569f0641d1a6dbd06378fb53f7c8913984753b86) kaydında sabitlendi. Sınav başlarken Sade ve referans ağı hesaplanıyordu. Yeni sahnelerde aday puanları bu kayıttan sonra hesaplandı.

## Hareket vektörleri

[Konum tespiti](motion.py) yerel hareketi ve önceki pikselin renk eşleşmesini kontrol eder. [Ekran düzeltmesi](balanced.py) zayıf sinyalde komşunun eski renge doğru sürüklemesini sınırlar. İkinci karede de ilk açılışın eski rengi kullanılır. İlk sıfırlamanın ardından kare başına tek ağ ölçümü var. Şekil ve derinlik etiketleri yalnız değerlendirmeye gider.

| 60–67, nesneli | Doğru işaret payı | Açılmaları yakalama | Yanlış alarm |
|---|---:|---:|---:|
| Komşu, ±0,75 piksel | %14,70 | %68,12 | %10,61 |
| Komşu 2, ±0,75 piksel | %96,96 | %86,76 | %0,073 |
| Komşu, yarım çözünürlük | %78,53 | %77,49 | %0,569 |
| Komşu 2, yarım çözünürlük | %79,50 | %69,65 | %0,482 |

Gürültüdeki yakalama hedefi %90. Yarım çözünürlükte kayıp 7,85 puan, sınır iki puan. İdeal tamsayı harekette iki kural 95.970 açılmanın tamamını buldu. Yavaş ızgarada hata eklenince Komşu 2'nin yakalaması çok düştü. Yanlış alarmı önlemek, eksik tespiti tek başına telafi etmiyor.

Dört sahnede hareket hatası bağımsız bir hesapta shader'a ve ağın geçmiş hizalamasına da uygulandı. Gürültülü 60 ve 61'in nesnesiz eşlerinde ilk Komşu'nun Sade'den farklı işlediği 275.017 piksel gözlemi Komşu 2'de sıfıra indi. Fakat 61'in nesneli eşinde şiddet Sade'de 1,383, Komşu 2'de 1,378. Bozuk akışta o sahnenin izini anlamlı ölçüde azaltamadı.

### Ayrı onarım ve kenar kontrolü

- [Renk destekli hareket onarımı](subpixel.py) yavaş nesneler için denendi. Bu aşamada 60–67 geliştirme kümesidir. [Ek sınav](EXTRA.md) olan 80–87'de gürültüde işaretlerin %95,11'i doğru, yakalama %58,45. Yarım çözünürlükte yakalama %36,43. 81 ve 83'te düşük kontrastlı çitler ciddi biçimde kaçtı. Bu sekiz ek sahnede yalnız konum ölçüldü.
- Aynı bozuk kayıtlar üzerinde onarım 61'de şiddeti 1,071'e düşürdü. Kenar hatası 6,760 → 8,853. 60'ta şiddet arttı. Ana aday değiştirilmedi.
- Sınavdan sonra 3×3 komşuluk desteğiyle [kenar korumayı](KENAR.md) denedim. 61'de kenar hatasını 7,405'ten 3,844'e indirdi. Sade 3,834. Aynı anda şiddet 1,746 → 2,274 çıktı. Sekiz sahnede ters renk %10,73 ile Sade'nin 1,14 puan üzerinde kaldı. Bu da bağımsız doğrulamadan geçmedi.

## Doğrulama ve sınırlar

Büyük CC_SILVER_AARDWOLD ağı CPU'da, Sade birleştirmesi yazılımsal Vulkan'da çalıştı. Yeni koşunun 40 numaralı kontrolünde eski Sade ekranları, ağ girdisi ve geçmiş özetleri, bağımsız birinci geçiş çıktıları birebir uyuştu. Ekstrapolasyon CPU karşılığı ile ölçüldü. [Hareket](vk/motion.comp), [komşu aktarımı](vk/transfer.comp) ve [son renk](vk/color.comp) shader'ları kayıtlı Sade üstünde zincirleme çalıştırıldı. 12 koşu × üç eş × iki sıra × 10 kare için [141.557.760 son RGB değerinde](vk/full.csv) NumPy ile sıfır fark görüldü. Ek hareket onarımı ve kenar tanısı NumPy ile sınırlı.

Bu ölçümler 256×256, SDR ve 2,00 güçte. Hareketler sentetik. Gerçek Cronos kaskı, RX 9070 XT, XeFG, HDR, 3,00 güç, kare süresi ve gecikme sınanmadı. Ek filtreler, komşu okumaları, geçici tampon ve atomik işlemlerin maliyeti açık. Üretimde Sade veya Ekstrapolasyon'un yerine koymayı önermiyorum.

**Sonraki araştırma önceliği** ilk karede ters renk ve ikinci karede eksik geçiş tahmini. Aynı sahnelere yeni katsayı uydurmadan önce gerçek hareket vektörleriyle arka plan, ince kenar ve ham NR çıktısı eşzamanlı izlenmeli.
