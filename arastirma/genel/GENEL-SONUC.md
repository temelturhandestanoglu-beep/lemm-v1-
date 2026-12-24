# Genel sınavın sonucu, 24 Aralık 2026

Sınırlar: [GENEL-SINAV.md](GENEL-SINAV.md), puanlamadan önce yazıldı. Her şey yazılımsal ekran kartında ölçüldü. Oyunda ve RX 9070 XT’de denenmedi, FPS ve gecikme burada ölçülmez.

**Sınanan paket:** `5dba0cd5`, [derleme 51605872792](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51605872792), bütün işleri yeşil. Görüntü sayıları `de58ac9a` üstünde alındı; aradaki kayıtlar Sade’nin gölgelendiricisine, motora ve hale kuralının geçerli piksellerdeki sonucuna dokunmuyor.

## Kısaca

- Görüntüde yeni bir bozulma bulunmadı. Tutmayan sınırlar aşağıda tek tek yazılı.
- Hata tarafında dokuz kusur bulundu ve düzeltildi. En ağırı: oyun açılırken birkaç iş parçacığı aynı anda ekran kartını yoklarsa süreç çöküyordu. Zorlama testinde önceki paket 6’da 6 çöktü, bu paket 10’da 10 açıldı.
- Eski oyunlarda koyu yüzeyde figürün ya da silahın yanındaki açık gri şerit duruyor. İki düzeltme denendi, ikisi de başka sahneyi bozdu, alınmadı.

## 1. Görüntü

Ortalamalar, küçük iyi (ayrıntı dışında). 18 kesit: on çizilmiş sahne, sekiz gerçek kesit.

| | Sade V3 2,00 | Sade V3 3,00 | Ekstrapolasyon 2,00 | Ekstrapolasyon 3,00 | Ortak Hızlı 2,00 | Ortak Hızlı 3,00 | Gerçek 2 |
|---|---|---|---|---|---|---|---|
| Çizgi izi | **1,06** | **1,10** | 1,21 | 1,51 | 2,34 | 2,78 | 1,52 |
| Ton lekesi, en kötü kare | 2,59 | 3,31 | **1,22** | **1,60** | 3,58 | 4,53 | – |
| Renk uzaklığı | **0,67** | **0,99** | 0,84 | 1,10 | 0,78 | 1,08 | – |
| Gerçek ayrıntı payı, gerçek resim | **0,92** | **1,05** | 0,65 | 0,76 | 0,93 | 1,05 | 1 |
| Titreme | 0,64 | **0,68** | **0,51** | 0,68 | 0,77 | 0,83 | – |

Sade V3 çizgide, renkte ve ayrıntıda önde. Ton lekesinde ve 2,00’daki titremede Ekstrapolasyon önde; bunu görüntüyü yumuşatarak alıyor, gerçek ayrıntının üçte biri gidiyor.

| | Ölçü | Sonuç |
|---|---|---|
| 1 | Çizgi izi | tuttu: ortalama ve on sahnenin hepsi |
| 2 | Ton lekesi | **tutmadı**: `cit`, `merdiven`, `ufuk`, `patlama`, `oyun` 2,5 basamağı geçiyor (3,00’da `cimen` da kıl payı). En kötüsü `oyun` 6,43 / 8,29 ve orada Ortak Hızlı’dan da kötü (5,90 / 6,99) |
| 3 | Benek | **tutmadı**: yalnız `silah` 11,6 / 12,0, sınır 7,6. Tek karede ekranın en kenarında ince soluk bir çizgi, gözle seçilmiyor |
| 4 | Renk | tuttu |
| 5a | Uzak duvarda ayrıntı | **tutmadı**: `tunel`, `yagmur`, `cit`, `silah`, `kesisen`, `patlama` 0,70–0,90 × Ortak Hızlı. Bunlar yalnız gren taşıyan düz duvarlar; dokulu dört duvarda Ortak Hızlı ile aynı. Sade V1 de baştan beri böyleydi |
| 5b | Gerçek resimde gerçek ayrıntı payı | 3,00’da tuttu. 2,00’da **bir kesitte tutmadı**: gerçek silah 0,75, sınır 0,85 (Ortak Hızlı 0,76, Ekstrapolasyon 0,61) |
| 6 | Titreme | tuttu |
| 7a, c, d | Hale koruyucusu açıkken öbür ölçüler, koyu piksel, koyu benek | tuttu, koyu piksel 0 |
| 7b | Göze çarpan sınır pikseli en çok 1/4 | **tutmadı**: 1793 → 570 (%31,8) ve 2347 → 671 (%28,6). Kalanlar dokulu yüzeyin tek pikselleri, görünen çizgi yok |
| 8 | Gözle | on sekiz kesitin en kötü karesine karşıtlığı artırılmış hâlde bakıldı. Şerit dışında göze çarpan kusur yok |

### Koyu yüzeydeki açık şerit

Eski oyun yolunda (derinlik yok), çok koyu bir yüzeyin önünden figür ya da silah çekilince arkasında yaklaşık üç kare süren açık gri bir şerit kalıyor. World at War karesinde olması gereken 9, V3 yaklaşık 25 (255 üzerinden). Sade V1, V2 ve yayımlanan 2.1.17’nin Ortak Hızlı’sında da var, Ekstrapolasyon’da yok.
**Neden:** ağın yeni açılan yerdeki ilk cevapları ikili yöntemde zayıf kalıyor, yöntem de onu benzer renkli uzak yerlerden tamamlıyor.

| Deneme | Fikir | Neden alınmadı |
|---|---|---|
| A1, `serit/yama_a1.py` | Figürle birlikte hareket eden yerler duvar sayılmaz | Şerit azalmadı: 6,43 → 6,67 |
| A2, `serit/yama_a2.py` | Cevabı yerden yere dağılan benzer renkli yerlere az güvenilir | `oyun` 6,43 → 5,92, ama `ufuk` 3,36 → 3,79 ve 4,12 → 4,63; ayrıca V3 artık V2 ile aynı görüntüyü vermezdi |

## 2. Özellikler birlikte

- **9 tuttu.** Hale koruyucusu HUD koruması, titreşim azaltma, titretme, ton ve renk eşleme ve eski iki güçle tek tek ve birlikte: kapalıyken ve Sade değilken 83.589.120 değerin hepsi 12:03 paketiyle aynı. Açıkken çizgi 38 → 2,9 ve 42 → 4,7 basamak, koyu piksel yok, titreme artmıyor (`edge_mix217.py`, WARP).
- **10 tuttu.** Aynı ayarlar 160 karede rastgele değişirken aygıt hatası ve geçersiz sayı yok (`edge_fuzz217.py`).
- **11 tuttu.** `third_party/mochizuki`, köprü, OpenFG ve OpenSR kaynakları 12:03 paketiyle aynı.

## 3. Hata ve dayanıklılık

- **12 tuttu.** Adres ve tanımsız davranış denetimiyle 2 × 1200 kare (tohum 24127, 24128): 0 bulgu. Aynı tohumla ikişer kez 2 × 1500 kare (24129, 24130): kare kare aynı, bellek 600. kareden sonra düz. 60 çözünürlük değişimi: yinelenen 43’ünün hepsi aynı çıktı.
- **13 tuttu.** Sonsuz değerler ayrı bir düzeltme istedi: 30,7 milyon değerin 1007’si bozuluyordu, şimdi 0.

### Bulunan ve düzeltilen kusurlar

| | Kusur | Kaynağı | Kayıt |
|---|---|---|---|
| 1 | Oyun açılırken birkaç iş parçacığı aynı anda ekran kartını yoklar ya da aygıt açarsa çökme: yükleme denetiminin tablosu ve aygıt listeleri kilitsizdi | OpenNR; 0.8.1’de de var | `892c5b1f` |
| 2 | Aynı anda kurulan kancalardan bir bölümü oturum boyunca eksik kalıyordu (80 kurulumun 21’i) | OpenNR; 0.8.1’de de var | `892c5b1f` |
| 3 | FFX bağlam tablosu ve D3D11 kancası iki iş parçacığıyla bozulabiliyordu | OpenNR, 0.8.1’de düzeltildi | `7da562a6` |
| 4 | Dört geçici işaret yalnız kaldıran iş parçacığını değil bütün oyunu etkiliyordu ve açık kalabiliyordu | OpenNR, 0.8.1’de düzeltildi | `e27f0c6f` |
| 5 | Oyundan çıkarken çökme: köprünün D3D12 nesneleri sürücünün iş parçacıkları gittikten sonra yıkılıyordu | OpenNR, 0.8.1’de düzeltildi | `6300ec76` |
| 6 | Açılıştaki ekran kartı yoklaması, o anda yapılan aygıtın başvurusunu da geri alabiliyordu | OpenNR, 0.8.1’de düzeltildi | `6300ec76` |
| 7 | Dört ayar kaydediliyor ama geri gelmiyordu: iki anizotropi seçeneği, XeFG ve XeLL yolu | OptiScaler, orada düzeltildi | `6300ec76` |
| 8 | Streamline kullanan bazı oyunlarda NR görüntünün yalnız sol üst köşesinde çalışabiliyordu | OpenNR, 0.8.1’de düzeltildi | `84350248` |
| 9 | Yeni hale kuralı sonsuz parlak pikselde geçersiz sayı üretiyordu | bizim | `27c214ca` |

1 ve 2 için kanıt: `tests/acilis217.cpp`, paketin kendi `OptiScaler.dll` dosyasıyla gerçek süreç. `e27f0c6f` ve 12:03 paketi zorlama koşusunda 0/6 ([51601263066](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51601263066)), bu paket 10/10. Bu sınama, katman ve 32 bit köprü artık her derlemede `acilis` işinde koşuyor.

### D3D12 hata ayıklama katmanı

Paketin kendisi ilk kez D3D12 hata ayıklama katmanı altında çalıştırıldı: Microsoft’un NuGet’teki yeni WARP’ı 1.0.23, gerçek süreç ([51609111555](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51609111555), [51612647957](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51612647957)). Her açılışta 120 kare, menü, iki boyut değişimi, ikinci görüntü zinciri ve çıkış; ayrıca oyunun ortasında çıkış.

- **DX12 ve DX11, yeni kurulumun ayarları:** hata yok.
- **Eski oyun ayarları** (yükselticisiz NR, XeFG): D3D11’den D3D12’ye köprü, NR’nin hareket kılavuzu ve XeFG gerçekten çalıştı, hata yok.
- **32 bit program:** bütün kareler köprüden geçti, iki boyut değişimi ve ikinci zincir dahil. Hata yok.
- **DX12, kare üretimi açık:** oyun çalıştı, katman iki tür hata bildirdi. Biri aşağıdaki 3. madde. Öbürü kaynak izleme kancasının, gölgelendiriciye açılmamış bir yığının GPU adresini sorması; OptiScaler’dan geliyor, görülen bir etkisi yok.

Windows Server 2022’nin kendi WARP’ı D3D11 ile D3D12 doku paylaşınca aygıtını kaybediyor; katman “suç süreçte değil” diyor. Eski oyun yolu bu yüzden yeni WARP ister. NR ağının kendisi bu makinede çalışmaz, Vulkan yok.

## 4. Menü, ayar dosyası, kurulum

- **14 tuttu.** Menüdeki her seçim kaydedilip aynen geri okunuyor. Bilerek kaydedilmeyen dört hata ayıklama seçeneği dışında.
- **15 tuttu.** 2.1.16, 2.1.17, 2.1.17 Ekstrapolasyon ve 12:03 paketinin ayar dosyaları açılıyor, görünümü değiştiren hiçbir seçenek kendiliğinden açılmıyor.
- **16, 17 tuttu.** OpenFG, OpenSR, köprü ve kurulum sınamaları geçti. Paket 1744 dosya, 12:03 paketiyle aynı liste; içeriği değişen sekiz dosya yeniden derlenen yedi DLL ve `SHA256SUMS.txt`.

## Bilinen, düzeltilmeyen

1. Koyu yüzeydeki açık şerit (yukarıda).
2. Ani ışıkta 1–2 kare süren renk kayması. Depo sahibinin isteğiyle bekliyor.
3. DX12’de kare üretimi açıkken oyun aynı pencereye **yeni bir komut kuyruğuyla** ikinci bir görüntü zinciri kurarsa, kare üretimi eski kuyrukta kalıyor. OptiScaler’dan geliyor, OpenNR 0.8.1’de de var. Depo sahibinin gönderdiği 18 günlükte bu yolun satırı hiç yok. XeFG’ye dokunmama kuralı yüzünden değiştirilmedi.
4. `KUR.bat` PowerShell 7 penceresinden başlatılırsa `Get-FileHash` bulunamıyor. Çift tıklayınca ve komut isteminde sorun yok. Dosya yayımlanan kurulumdan geldiği için değiştirilmedi.
5. `[Hotfix] ManualInputPolling` ayarını okuyan kod yok; yukarıdan böyle geliyor.
