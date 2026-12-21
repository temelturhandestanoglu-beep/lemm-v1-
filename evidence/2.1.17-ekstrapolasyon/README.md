# Lemmylevni 2.1.17 · Ekstrapolasyon

[Ana paket ve 2.2’den geri dönüş](kurulum.md) · [Yeni tam kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.17-ekstrapolasyon/Lemmylevni-2.1.17-Tam-Kurulum.zip)

[Kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/470134b9f015f512f67a7b077c7961140f268a57) · [İlk 2.1.17 ile farklar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/51c9e0a75cec923a9ffc1da4ad832c0cd858244f...470134b9f015f512f67a7b077c7961140f268a57) · [Derleme ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50884838852) · [Ayrıntılı ölçümler](sonuc.json) · [Deney kodu](YONTEM.md)

## Kapsam

Ürün ilk 2.1.17’nin [51c9e0a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/51c9e0a75cec923a9ffc1da4ad832c0cd858244f) kaydına dayanıyor. 2.2’deki görüntü ve kare üretimi değişiklikleri bu sürümde yok. 2.1.17’nin mevcut ekstrapolasyon yolu menüden yeniden seçilebiliyor. Kayıtlı `MochizukiRenoFastMethod` değeri 0 olan eski profillerin davranışını değiştirmemek için yeni seçim ayrı tutuldu.

**Insert → NR → Geçiş modu** listesinde **Gerçek geçişler**, **Ortak Hızlı 2 Geçiş** ve **Ekstrapolasyon** ayrı satırlardır. Gelişmiş görünümde aynı liste **Geçişler** bölümünde bulunur. İlk 2.1.17’de Hızlı kullananlar yine Ortak Hızlı ile başlar. Ekstrapolasyonda aynı model bir kez çalışır. İki hızlı yöntem 1,00–3,00 arasındaki **Geçiş gücü** ayarını paylaşır. Ekstrapolasyon için 1,00 ek güçlendirme uygulamaz. İki hızlı yöntemde de kare yeniden kullanımı beklemeye alınır ve ilgili tercih korunur.

Ürün kodundaki değişiklikler menü, çeviri anahtarı, Türkçe karşılığı, ayar tanımı ve mevcut çalışma zamanına gönderilen seçimle sınırlı. [Denetim](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/470134b9f015f512f67a7b077c7961140f268a57/tests/lemmylevni2/timing_review217.py) altı dosyadaki değişiklikleri geri kurup özgün git nesneleriyle karşılaştırır.

## Kurulum doğrulaması

İlk 2.1.17 arşivi (416.375.334 bayt) SHA-256 ile doğrulandı. Bu arşive yeni Windows derlemesinden [yalnızca OptiScaler.dll yerleştirildi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/470134b9f015f512f67a7b077c7961140f268a57/tests/lemmylevni2/extrapolation217.py). Ayrıca SHA256SUMS.txt içindeki bu dosyanın özeti güncellendi. Diğer **1.603 dosya** ilk 2.1.17 ile bayt bayt aynı. Bunlara iki Mochizuki modeli, çalışma zamanı, gölgelendiriciler, kurucu ve varsayılan ayarlar dahil.

| Dosya | SHA-256 |
|---|---|
| Özgün 2.1.17 ZIP | `e9aecd6c230df40e8aa04636d447c92cff1534e7b620bffb83d07a9749eaa28e` |
| Yeni OptiScaler.dll | `ebe5891e19b8010e2c281cc2c3a2aa52d9f3a927535a9779fcf905bb71a55aea` |
| Yeni SHA256SUMS.txt | `f8ddf66ca13f67a957e797d1c82a7500030e889ba0e85ef69a51865c6385ae48` |

Windows PowerShell 5.1 ile x86 ve x64 deneme kurulumları, aynı kurulumun yenilenmesi, ilk 2.1.17’den güncelleme, dosya onarımı, kaldırma ve profil korunması sınandı. 2.1.16’dan standart derlemeye yükseltme kontrolü de ayrı çalıştırıldı. ZIP’in içindeki OKU.md ilk 2.1.17’ye ait. Ekstrapolasyon kullanımını yukarıdaki bölüm açıklar.

## Sonuçlar

- 34 yerel denetim, 409 NR menü kontrolü, 2.240 Gerçek → Hızlı → Gerçek geçişi, 67.200 güç değişikliği ve 63 ekstrapolasyon seçim döngüsü geçti.
- Türkçe ve İngilizce arayüzde, gömülü Hack yazı tipiyle %60 ile %200 arasında yedi ölçek sınandı. ImGui çekirdeği 42.238 kare ve 7.560 yapay fare tıklaması işledi. 2.100 yöntem değişimi, 1.050 kez aynı seçeneğin korunması ve 630 iptal geçti. Test kopyasında hızlı seçeneklerin sırası değiştirildiğinde denetim hatayı yakaladı. ASan ve UBSan hata vermedi. Windows penceresi veya oyun açılmadı.
- Gerçek ayar okuma ve yazma işlevleriyle 540 SimpleIni kayıt döngüsü sınandı. Devre dışı bırakma, etkinleştirme, eski sürümde kaydetme, yeni sürümde tekrar açma ve geçersiz başlangıç değeri dahil. XeFG çarpanı, eski yöntem ve kare yeniden kullanımı kaydı korundu.
- İki filtrede 10 güç düzeyi denendi. 144 karenin her biri sabit güçle başlatılan referansla aynıydı. 1,00 gücünde tek Gerçek geçişle birebir eşleşti.
- Hafızalı deneme filtresiyle 368 yöntem değişikliği ve 1.152 karede sıfırdan başlatılmış referansla aynı çıktı alındı. Sıfırlamayı bilerek yok sayan karşı deneyde 683 karede fark oluştu.
- Ayrı [clang-format denetiminde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50884838832) [ilk 2.1.17’deki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50880136145) aynı 19.823 biçim uyarısı var. Konum ve metinler karşılaştırıldı. Yerel işlem izleyicisi nedeniyle LeakSanitizer yerel koşuda kapalıydı. GitHub’daki standart testlerde bu ayar değiştirilmedi.

## Hareket ve görüntü farkı

İkinci çalıştırmada ham ölçüm dosyası ve görüntü özetleri birebir eşleşti. 24 hareketli sahne ve iki kontrol, 128 × 72 SDR, 14 kare, iki filtre. İki giriş yalnız eski karelerdeki nesne renginde farklı. Girişler eşitlendikten sonra nesnenin arkasından açılan ilk dört karede her güç için 848.778 kanal örneği ölçüldü. Ortadaki üç sütun iki çıktı arasında farklı olan örneklerin sayısı. Son sütun ise aynı karede Ekstrapolasyon ve Ortak Hızlı çıktılarının ne kadar farklı olduğunu gösteriyor. İlk iki kare dışarıda tutularak tüm görüntüde 0–255 ölçeğinde ortalama mutlak kanal farkı hesaplandı.

| Güç | Ortak Hızlı | Ekstrapolasyon | Gerçek geçişler | Ekstrapolasyon ve Ortak Hızlı arasındaki ortalama fark |
|---|---:|---:|---:|---:|
| 2,00 | 319.291 | 0 | 0 | 5,70 |
| 3,00 | 362.218 | 0 | 0 | 6,25 |

Girdiler eşitlendikten sonra tam karede güç başına 10.838.016 kanal örneğinde ekstrapolasyon ile iki ayrı geçmişin etkisi ayırt edilemedi. Tek kareyi kullanan filtrelerde iki aşama arasında eski nesne rengi aktarılmaması beklenir. Renk ve kenar görüntüsü güçlendirmenin sonucunda değişebilir. Bu sayılar fiziksel ekran kartında veya Cronos gibi gerçek oyunlarda iz kalmayacağı anlamına gelmez. Eğitimli ağın kendi geçmişi, oyundaki hareket vektörleri, FPS, VRAM ve gecikme burada ölçülmedi.
