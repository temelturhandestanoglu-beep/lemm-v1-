# Lemmylevni 2.0.0 (OpenNR v0.7.1 tabanı)

Taslak sürüm. Oyunda test edilmedi; fiziksel GPU erişimim yok.

## Bu sürüm nedir

Lemmylevni 2.0, OpenNR-OptiScaler v0.7.1'in (MatheusFerreiraS, `v0.7.1-opennr`, commit `9ece2b51`) değiştirilmemiş
kaynağının üzerine Lemmylevni'den iki özellik eklenerek kuruldu:

1. F5 hareket tahmini
2. Daniel NeuralHub v0.10.0-pre.1 ile NR

Bu iki özellik varsayılan olarak kapalı. Kapalıyken her şey OpenNR v0.7.1 gibi çalışır: FG (XeFG, OpenFG), 32-bit köprü,
mochizuki, lmxxf, Daniel 0.9.0 ve menü aynıdır. Lemmylevni 1.1.x'in diğer özellikleri bu sürümde yok.

Menü başlığında `Lemmylevni 2.0.0 (OpenNR v0.7.1)` yazar.

Paketin içeriği OpenNR'nin kendi paket betiğiyle (`tools/PACKAGE_RELEASE.ps1`) üretilir. Bu yüzden OpenNR'nin kendi
paketinde olmayan şeyler burada da yok:

- Ayrı depolardan derlenen OpenFG çalışma zamanı (`OpenFgRuntime.dll`); XeFG ile kare üretimi bundan etkilenmez.
- mochizuki çalışma zamanı.
- Daniel'in dosyaları.

Oyun klasörünüzde bunlardan olanlar kurulumda silinmez.

## 1. F5 hareket motoru

Ölçeklemesiz NR'de (eski oyunlar, `PresentWithoutUpscaler`) kare üretiminin hareket bilgisi artık iki kaynaktan birinden
gelebilir:

- **FidelityFX Optical Flow** (varsayılan): OpenNR'nin kendi yolu.
- **F5**: janblade'in OptiScaler-F5-DLSSNR-Multipass'ındaki blok eşleştirme. Kamera modeli kullanır, sabit HUD'u ve
  açığa çıkan arka planı ayrı ele alır.

Menüde: NR sayfası > "Ölçeklemesiz NR" açıkken "Hareket motoru". F5 seçilince dört alt ayar görünür: kamera modeli,
kenara duyarlı eşleştirme, sabit HUD ve açığa çıkan arka plan. Hepsi varsayılan olarak açık.

- Değişiklik bir sonraki karede uygulanır. Yeni motorun geçmişi sıfırdan başlar.
- F5 başlayamazsa ya da bir karede hata verirse o oturum boyunca FidelityFX kullanılır. Günlüğe bir uyarı yazılır.
- F5'in sahne geçişi algılaması, FG ve NR geçmişini OpenNR'deki gibi sıfırlar.

F5'in kaynağı Lemmylevni 1.1.x'te kullanılan sürümdür (janblade rev `4d72d53e`, GPL-3.0). Lemmylevni'nin F5 çevresine
eklediği katmanlar taşınmadı:

- gecikmeli güven ve kılavuz güvenlik denetimi
- F5Auto (F5 kılavuz vermezse kendiliğinden FidelityFX'e geçiş)
- arka planda hazırlık

## 2. Daniel 0.10 (NeuralHub v0.10.0-pre.1)

NR menüsünde "NR runtime" listesine **Daniel 0.10 (NeuralHub)** eklendi; INI'de karşılığı `NrBackend=daniel010`.

- **Gereken:** Bilgisayarınızda NeuralHub v0.10.0-pre.1 kurulu olmalı ve NeuralHub'a bir NR modeli
  (nvngx_dlssnr.dll) içe aktarılmış olmalı. Paket NeuralHub'ın hiçbir dosyasını içermez. Mevcut kurulum Windows
  kayıt defterinden (NeuralHub'ın kendi kurulumu) ya da oyun klasöründeki `DanielMFG\` klasöründen bulunur.
  Başka bir yerdeyse OptiScaler.ini'ye `[DanielMFG] RuntimePath=` ve `DataPath=` yazın.
- **Sürüm kontrolü:** Yalnız tam v0.10.0-pre.1 yüklenir; boyut ve SHA-256 eşleşmeli. Başka bir NeuralHub sürümü
  yüklenmez, menüde nedeni yazar.
- **Kapsam:** Yalnız ölçeklemesiz NR'de çalışır, yani eski oyunlarda (D3D9/10/11/12, Vulkan, OpenGL, 32-bit köprü dahil).
  Ölçekleyicisi olan oyunda kare NR'siz geçer.
- **Taşınmayanlar:** Daniel'in FG'si taşınmadı. Kare üretimi OpenNR'nin XeFG'si ya da OpenFG'sidir.
- **Ayarlar:** Menüde model (Auto/HT/CC), kalite (Fast/Reference/Superfast), geçiş sayısı, yapı ve ton yoğunluğu var.
  Değişiklik NeuralHub'ın ayar dosyasına yazılır ve oyun açıkken uygulanır.
- **Motor değişikliği:** NrBackend değişikliği oyunu yeniden başlatınca geçerli olur.

Nasıl çalışır:

1. NeuralHub hostu, NR ilk kez istendiğinde ayrı bir iş parçacığında bir kez başlatılır.
2. Başlatma, hostun herkese açık üç işlevi üzerinden yapılır: `NeuralHub_HostAbi`, `NeuralHub_HostVersion` ve
   `NeuralHub_HostStart`.
3. Paketteki kopya taşıyıcısı (`OptiScaler\Daniel010\amd_fidelityfx_dx12.dll`) bir FFX sağlayıcısı gibi görünür.
   NeuralHub bu sağlayıcıya NR uygular.
4. Her karede hostun NR sonucunu gerçekten koyduğu denetlenir. Koymadıysa kare NR'siz gösterilir.
5. Taşıyıcının çağrısı reddedilirse o oturumda Daniel 0.10 kapanır.

Hostun koduna dokunulmaz. Yalnız hostun KERNEL32 içe aktarma tablosundaki beş kayıt, hostun yalnız taşıyıcıyı görmesi
için yönlendirilir.

Bu yol Lemmylevni 1.1.x'teki Daniel 0.10 entegrasyonundan, OpenNR'nin yapısına uyacak şekilde küçültülerek alındı.
Lemmylevni 1.1.x'te bu yolun oyunda çalıştığına dair kaydım yok.

## Kurulum (KUR.bat, Türkçe)

Zip'i bir klasöre çıkarın ve **KUR.bat**'e çift tıklayın. Oyunun .exe dosyasının bulunduğu klasörü seçin.

**32-bit oyun (ör. Black Ops II):**

- Oyunun grafik API'si exe'den bulunur. Gerekirse kurucu size sorar.
- Oyunun yanına köprü konur: D3D10/11 için `dxgi.dll`, D3D9 için `d3d9.dll`, OpenGL için `opengl32.dll`.
- `OptiScaler64\` klasörüne şunlar kurulur: 64-bit OptiScaler, köprü hostu, bağımlılıklar, Daniel 0.10 taşıyıcısı ve
  lmxxf.
- Mevcut `OptiScaler64\OptiScaler.ini` korunur.
- Yeni kurulumda INI'de NR ölçeklemesiz yolda açılır ve FG olarak XeFG seçilir.
- Kurucu NR motorunu sorar. Enter'a basarsanız mevcut INI'deki seçim kalır. Yeni kurulumda NeuralHub v0.10.0-pre.1
  bulunduysa Enter Daniel 0.10'u seçer.
- Mevcut NR dosyalarınız (mochizuki, Daniel 0.9.0 vb.) silinmez.
- Üzerine yazılan her dosya `Lemmylevni-yedek-<tarih>` klasörüne kopyalanır.
- Oyun klasöründe başka bir `dxgi.dll` varsa (ör. ReShade) kurucu önce onay ister.

**64-bit oyun:** OpenNR'nin kendi kurulumu (`Setup.ps1`) açılır; soruları İngilizcedir. Ardından Daniel 0.10'u seçmek
isteyip istemediğiniz Türkçe sorulur.

**Kaldırma:**

- 32-bit kurulumu **KALDIR.bat** kaldırır: kurduğu dosyaları siler ve yedeği geri koyar.
- 64-bit kurulum için OpenNR'nin `Uninstall_OptiScaler_NR.bat` dosyasını kullanın.

## Yeni INI anahtarları

| Anahtar | Varsayılan | Anlamı |
|---|---|---|
| `[DlssNr] LegacyFlowEngine` | 0 | 0 FidelityFX Optical Flow, 1 F5 |
| `[DlssNr] LegacyFlowCamera`, `LegacyFlowEdges`, `LegacyFlowStillHud`, `LegacyFlowBackground` | true | F5'in dört ayarı |
| `[DlssNr] NrBackend` | daniel | `daniel010`: Daniel NeuralHub v0.10.0-pre.1 |
| `[DlssNr] DanielNrModel`, `DanielNrQuality`, `DanielNrPasses`, `DanielNrStructure`, `DanielNrTone` | Auto, fast, 1, 1, 0 | Daniel 0.10 ayarları |
| `[DanielMFG] RuntimePath`, `DataPath` | boş | NeuralHub kendiliğinden bulunamazsa yolu |

## Test durumu

Hepsi GitHub Actions'ta, aynı commit üzerinde:

- **Derleme:** OptiScaler (MSVC, Release x64), 32-bit köprü, lmxxf runtime ve Daniel 0.10 taşıyıcısı. Taşıyıcının 9
  dışa aktarımı derleme günlüğünde listelenir.
- **Birim ve kaynak testleri** (`tests/lemmylevni2/run.py`, 18 test): 8'i AddressSanitizer ve
  UndefinedBehaviorSanitizer ile derlenip çalıştırılan C++ testi, 10'u kaynak ve paket denetimi. Her biri OpenNR v0.7.1
  içe aktarımında başarısız, 2.0'da başarılı.
- **Kurucu testi** (`tests/lemmylevni2/installer_test.ps1`): Windows PowerShell 5.1 ile gerçek paket üzerinde yeni
  kurulum, ikinci kurulum, yabancı `dxgi.dll` ile durma, eski kurulumun üzerine güncelleme ve iki kaldırma.
- **Taslak kontrolü:** Taslak dosyaları indirilip SHA-256 ve içerik olarak doğrulandı. Pakette NVIDIA, NeuralHub ya da
  Daniel dosyası olmadığı denetlendi.

Yapılmayan: oyun testi, GPU üzerinde F5 ya da NeuralHub çalıştırma, FPS ölçümü.

## Emekliye ayrılan testler

Lemmylevni 1.1.x'in 1032 test dosyası bu dala alınmadı, çünkü sınadıkları kod 2.0'da yok. Liste ve gerekçeler:
`tests/lemmylevni2/RETIRED.md`. Testlerin kendisi `work/lemmylevni-1.1.8` dalında duruyor.

## Lisanslar

- OptiScaler ve OpenNR: GPL-3.0.
- F5 (janblade/OptiScaler-F5-DLSSNR-Multipass): GPL-3.0. Lisansı `Licenses\F5_LICENSE.txt`, kaynak notu
  `Licenses\F5_NOTICE.txt`.
- FFX API başlıkları (AMD): MIT.
- NeuralHub danielblnc'nindir ve pakette yoktur.
