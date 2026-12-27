# 39. seri · Ortak RGB kaymasının ilk iki ölçümü

**Harbor’ın sekiz koşulunda üç yöntem de Keel38’e göre iz ve dalgayı azalttı. Koyu ve giriş rengi sabit frenlerde enerji arttı.** Karşıt renkler korundu, önceki renk adımları kaldı. Üç yöntemde de daha çok taşma oluştu. Bu kayıt bir sürüm seçimi içermiyor.

[Ön kayıt](SILL39-PLAN.md) · [Hesap](sill39.py) · [İlk alanlar](evidence/sill39_old.json) · [Harbor 39a](evidence/harbor39a_score.json) · [Fren ayrımı](evidence/pairbrake39a.json) · [Keel38](KEEL38.md)

## Kapsam

Güç 3,00. Yerel yazılımsal Vulkan, iki vekil ağ (`base`, `alt`). Her yöntem Keel38’in kendi merkez ve duvar sonuçlarını kullanıyor. Geçmiş geçerli, kullanım tam, boşluk sıfır, yenilik işareti pozitif ve merkez değişimi bilinmiyorsa son gösterimde üç kanala aynı tamsayı kaymayı uygulayabiliyor. Kırpma ve yarı duyarlıklı saklama için ortak pay aranıyor.

- Sill ikinci ölçümün ortak parlaklık hatasını kullanıyor.
- Lintel iki birikmiş hataya tek katsayıyı en küçük karelerle uyduruyor.
- Jamb aynı yöndeki iki tahminden küçük mutlak değeri alıyor, ters yönlerde kaydırmıyor.

İlk sekiz geliştirme koşulunda 208.268 merkez var. Üç yeni yöntemin de olay ve temiz RGB8 dilim özetleri Keel38 ile sekiz koşulda eşleşti. İz MAE 0,154200, dalga RMS 0,586142, karşıt renk RMS 0,616078. V3’e göre 1.172 yeni renk adımı ve 396 taşma bulunuyor. Bu grupta üç hesap arasında bir ayrım ölçülmedi.

## Harbor 39a

Sekiz koşulda toplam 125.412 merkez, altı yaş, beş geçiş. İz ve renk, olay çıktısı eksi aynı yöntemin temiz eşi üzerinde ölçülüyor. Dalga bu farkın ardışık değişiminin RGB RMS değeri. Tabloda tamsayı toplamları birleştirildikten sonra ilgili örnek sayısına bölündü. Tepe, en yüksek piksel hareket enerjisidir ve kod² cinsindendir.

| Yöntem | İz | Dalga | Renk | Yeni renk adımı | Yeni taşma | Tepe |
|---|---:|---:|---:|---:|---:|---:|
| V3 | 0,797190 | 1,419932 | 1,400523 | — | — | 2.225 |
| Keel38 | 0,327678 | 1,106610 | 1,031186 | 6.043 | 2.730 | 747 |
| Sill | 0,322080 | 1,080469 | 1,031186 | 6.043 | 3.882 | 747 |
| Lintel | 0,322214 | 1,080903 | 1,031186 | 6.043 | 3.981 | 747 |
| Jamb | 0,322188 | 1,080182 | 1,031186 | 6.043 | 3.846 | 747 |

Örtücülü kolda 752.472 merkez-yaş içinde Keel38’e göre RGB’si değişenlerin sayısı sırasıyla 10.999, 11.328, 10.671. Temiz eşte değişen örnek yok. İki kolda da R−G ve B−G bileşenleri aynı kaldı. Bu sayede sekiz koşulun her birinde renk RMS eşit. V3’ün olay rengi sabitken bir kodu aşan yeni renk adımlarının hiçbiri giderilmedi, yenisi de eklenmedi. Ancak parlaklık hareketi değişti. V3’e göre yeni taşma sayısı, Keel38’in sayısını 1.152, 1.251 ve 1.116 aşıyor.

## Fren alt kümesi

Enerji, ardışık olay eksi temiz farklarının RGB değişim kareleri toplamı. Fren iki ardışık kamera hızında `0 < yeni < önceki` geçişlerini kapsıyor. Koyu alt kümede aynı dünya konumunun fiziksel giriş RGB’sinin iki uçta da eşit olması gerekiyor.

| Yöntem | Tüm 627.060 geçiş | 75.416 fren | Koyu ve aynı girdi, 46.752 fren | Koyuda Keel38’e göre |
|---|---:|---:|---:|---:|
| V3 | 3.792.850 | 478.930 | 219.380 | — |
| Keel38 | 2.303.668 | 391.245 | 228.407 | — |
| Sill | 2.196.113 | 364.825 | 246.607 | +%7,97 |
| Lintel | 2.197.881 | 365.660 | 247.526 | +%8,37 |
| Jamb | 2.194.947 | 364.001 | 245.905 | +%7,66 |

Jamb’da bütün frenlerin enerjisi Keel38’den %6,96 düşük. Aynı yöntemin koyu alt kümesinde 2.820 geçişte 8.797 kod² kazanım, 6.647 geçişte 26.295 kod² kayıp var. Özellikle ikinci ağda gölge altında 24 kare/sn’de bu alt kümenin enerjisi Keel38’de 34.919 iken Jamb’da 55.636. İlk ağın aynı koşulunda ise 65.286’dan 62.598’e düştü. Üç yöntemde de koyu frenlerdeki 1.837 renk adımı kaldı.

## Kaydın sınırı

[İlk alanlar](evidence/sill39stats.json) ve [Harbor kaydı](evidence/harbor39a_record.json) ayrı tutuldu. [Standart 52 koşul incelemesi](review39.py) için gereken kamera, Saçak, Fener ve ilk 44 koşul kayıtları bu özete dahil değil. [Drift yöntem listesi](evidence/drift39a_methods.json) ölçüm sonucu içermez. Eksik koşullar sıfır kayıp olarak sayılmadı. Bu ölçümler gerçek oyun ağı, fiziksel GPU performansı veya diğer güç seviyeleri hakkında sonuç vermiyor.
