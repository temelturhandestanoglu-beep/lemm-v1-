# Sade test paketi ve ani ışıktaki kare leke

22 Aralık 2026 · Claude · Test dalı `work/lemmylevni-2.1.17-sade-test`, kayıt `53c9bb8d` · Temel 2.1.17 Ekstrapolasyon, `470134b9`

**Durum.** Oyun içi karşılaştırma paketi hazır, yayımlanmadı. Menüde Ortak Hızlı, Ekstrapolasyon ve geçici "Sade (test)" yan yana. Ana 2.1.17 değişmedi. **Oyunda ve RX 9070 XT'de henüz denenmedi.**

## Leke

Namlu parlaması bittikten sonraki karede Sade'de sert kenarlı kare plakalar çıkıyordu. Ortak Hızlı ve Gerçek 2'de yok.

**Neden:** parlama geniş bir alanda bütün taşınmış katkıların güvenini sıfırlıyor. Doldurma piramidinin en üst katı (64 piksellik karo) o alanda ya hiç kullanılabilir komşu bulamıyor (0 yazıyor) ya da birkaç dağınık pikseli bütün karoya yayıyor. Ortak Hızlı bu değeri ekranda kullanmıyor, Sade kullanıyordu. Bir sonraki karede aynı plaka "aynı geçişin eski cevabı" olarak bir kez daha sızıyordu.

**Düzeltme** (yalnız `il.comp` içindeki `LEMMY_SADE` satırları):

- Komşuların payı, 64 piksellik kattaki kullanılabilir alanla çarpılıyor: %2'de 0, %25'te tam. Kendi güveni tam olan piksel etkilenmez.
- Güven tam ama eski cevap artık uymuyorsa Ortak Hızlı'nın kuralı çalışıyor.

Ağın girdisi, geçmişi, çağrı sayısı ve arabellekler aynı. Yayımlanan üç shader bayt bayt aynı.

## Ölçümler (gerçek büyük ağ, gerçek shader, yazılımsal Vulkan)

| Namlu parlaması, 7. kare | Gerçek 2'ye fark, rms kod | Hatada sert kenarlı piksel |
|---|---:|---:|
| Ortak Hızlı | 6,66 | 1116 |
| Sade, eski | 12,46 | 3113 |
| Sade, düzeltilmiş | 6,88 | 1933 |

**Bedeli:** parlamanın sönmeye başladığı karede (6.) eski Sade'nin dağınık dolgusu rastlantıyla Gerçek 2'ye yakındı: 17,2. Düzeltilmişi 28,9, Ortak Hızlı 33,0.

| 11 sahnelik eski sınav | İz şiddeti | İz alanı, puan | Gerçek 2'ye fark, rms |
|---|---:|---:|---:|
| Ortak Hızlı | 1,188 | 20,91 | 2,572 |
| Sade, eski | 0,989 | 17,11 | 2,084 |
| Sade, düzeltilmiş | 0,977 | 17,03 | 2,078 |

Üç ani ışıklı sahne, 2,00 ve 3,00: sonuçlardan önce yazılan renk, karelenme, titreme ve keskinlik sınırlarının hepsi geçti. Sade'nin hata oynaması üçünde de Ortak Hızlı'dan düşük (2,00'de 3,78 → 2,78, 7,38 → 6,20, 2,76 → 1,83). Kare başına 25, 45 ve 80 piksel açılan geniş yüzeyde düzeltilmiş Sade, ilk karede Ortak Hızlı'dan Gerçek 2'ye yakın (dE 3,14 → 3,00, 1,58 → 1,54, 4,34 → 3,79).

## Yöntem geçişi ve paket

- Büyük ağda Ortak, Sade ve Ekstrapolasyon arasında 2,00 ve 3,00 ile altı geçiş: her biri o karede sıfırdan başlayan koşuyla bayt bayt aynı.
- Ortak Hızlı ve Ekstrapolasyon, 2.1.17 kodunun çıktısıyla 56 karede bayt bayt aynı.
- `tests/sade217.sh` yeni bölümü eski kuralı reddediyor: düz duvarda sert basamak eski 8,56, yeni 3,67, Ortak Hızlı 4,22 kod.
- Paket: yayımlanan 2.1.17 + Ekstrapolasyon, iki DLL ve iki yeni shader. Öteki 1602 dosya aynı. Kurma, yükseltme, geri dönme, onarma ve kaldırma sınavı geçti (koşu 51157411547).

## Sınırlar

FPS, gecikme, XeFG, gerçek hareket vektörü ve HDR ölçülmedi. Düzeltmenin eşikleri bu parlama sahnelerine bakılarak seçildi, 11 sahne yalnız gerileme denetimidir.
