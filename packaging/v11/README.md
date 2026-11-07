# Lemmylevni 1.1 paketleme ve kurulum altyapısı

Etkin sonlandırıcı `finalize.py`, etkin PowerShell katmanı
`packaging/h024/overlay/installer` altındadır. H024 adı kalıcı kurulum
günlüğünün şema kimliğidir; ürün sürümü 1.1'dir. Bu kimliği değiştirip eski
yedeklerin erişimini kesmeyin.

## Paketi yeniden oluşturma

Derlenmiş OptiScaler ve Mochizuki DLL dosyaları hazır olduğunda:

```text
python packaging/v11/finalize.py \
  --baseline <çıkarılmış-doğrulanmış-1.1-veya-son-1.0-paketi> \
  --host <derlenen-OptiScaler.dll> \
  --host-revision <40-haneli-tam-kaynak-commit> \
  --host-sha256 <derlenen-DLL-SHA-256> \
  --runtime <derlenen-MochizukiNrRuntime.dll> \
  --runtime-revision <Mochizuki-kaynak-kimliği> \
  --runtime-sha256 <Mochizuki-DLL-SHA-256> \
  --stage <henüz-olmayan-hedef-klasör>
```

Teslim edilen 1.1 paketinin çıkarılmış kopyası yeniden paketleme girdisi
olabilir; ayrıca eski 1.0 arşivine gerek yoktur. Ortak SDK/uyumluluk dosyaları
ve mevcut 32 bit köprüler bu doğrulanmış girdiden alınır. Sonlandırıcı
eski paket üzerinde değişiklik yapmaz. Yeni host DLL derlemesini kendisi
üretmez; derleme adımı tam kaynak altyapısına aittir.

İsteğe bağlı sunum gözlemcisi ayrıca derlendiğinde aynı komuta
`--observer <LemmylevniPresentationObserver.exe> --observer-sha256 <gerçek-SHA-256>
--observer-revision <40-haneli-tam-kaynak-commit>` eklenir. Bu üç alan birlikte
gerekir; dosyanın özeti, x64 mimarisi ve EXE rolü denetlenir. Alanlar verilmezse
`presentation_observer.included=false` yazılır, gözlemci yükü eklenmez ve temel
kurulum çalışır. Önceki paketin gözlemci dosyası kendiliğinden devralınmaz.

`--test-stage`, eski host ile yalnız kurucu dosya testleri yapılan ara
paketler içindir. Böyle bir paket `native_host_build_required=true` ve
`test_stage=true` taşır; tamamlanmış 1.1 sürümü olarak teslim edilmez.

Paket yalnız etkin çalışma zamanı eşlemesini, model hazırlama araçlarını,
doğrulanmış köprüleri, Türkçe kurucuyu, Türkçe kılavuzu ve lisans kayıtlarını
içerir. Kaynak kod ayrı teslim edilir. NVIDIA model ağırlıkları ve kapalı
model sağlayıcı DLL dosyaları arşive eklenmez.

## Bileşen bildirimi

Kurulu bileşen kaydı çalışma zamanı altında `OptiScaler/components.json`
konumundadır. Güncelleme klasörünün kökündeki `component-update.json` örneği:

```json
{
  "schema": 1,
  "product": "Lemmylevni",
  "series": "1.1",
  "components": [{
    "id": "core",
    "version": "1.1.1",
    "abi": "L11Core1",
    "requires": {"mochi": "Mochi1", "xefg": "XeFG1.3", "xell": "XeLL1.3"},
    "files": [{
      "path": "dxgi.dll",
      "source": "payload/OptiScaler.dll",
      "sha256": "<gerçek-64-haneli-SHA-256>",
      "bytes": 123,
      "architecture": "x64",
      "exports_sha256": "<doğrulanmış-dışa-aktarma-sözleşmesinin-SHA-256-kimliği>"
    }]
  }]
}
```

Bu şablondaki boyut ve kimlikler örnektir; gerçek dosyalardan hesaplanmadan
kullanılamaz. 32 bit oyunda host hedefi `OptiScaler64/OptiScaler.dll` olur.
Bildirimde hedef yol oyun klasörüne, kaynak yol güncelleme klasörüne göredir.

`core`, `mochi`, `mfg`, `xefg`, `xell`, `models`, `bridges`, `observer`, `openrr`
bileşen kimlikleridir. `openrr` desteklenmez. Sağlayıcı/köprü dosyaları bu
seri için sabittir. Modeller yalnız üç doğrulanmış yerel model kimliğiyle
kurulabilir. Diğer bileşenlerde var olan dosyaların bağımsız güncellenmesi
desteklenir; rastgele yeni çalıştırılabilir dosya eklenmez.

`observer` isteğe bağlıdır; çekirdeğin bağımlılık listesine eklenmez. Dosyası
sağlandığında `runtime` kapsamı ile x64 oyunda çekirdek proxy DLL'sinin yanında,
x86 oyunda `OptiScaler64/LemmylevniPresentationObserver.exe` yolunda kurulur.
Dosya yokken bileşen listesi boştur ve kurulu görünmez. Var olan gözlemci
dosyası aynı bileşen güncelleme/geri alma sözleşmesine tabidir. Yardımcısı
olmayan eski x64 kurulumun kapsamına yeni EXE sessizce eklenmez; kapsam
değişikliği için önce mevcut kurulum kaldırılıp yeni tam paket kurulmalıdır.

## Oyuna giriş seçimi

x64 DirectX 9 için `d3d9.dll`, OpenGL için `opengl32.dll`, DirectX 10/11/12
için `dxgi.dll` kullanılır. Birden çok yol varsa etkileşimli kurucu seçenek
sunar; komut satırında `-Entry dx9|opengl|dxgi` ile seçilir. Seçilen proxy
canonical yerleşim, dosya yedeği, çekirdek bileşeni ve geri alma hedefidir.
Eski şema-1 DXGI kurulum kaydı olduğu gibi kabul edilir; yeniden kurulum
girişini sessizce değiştirmez.

x64 Vulkan için çekirdeğin `vulkan-1.dll` dışa aktarma sözleşmesi yoktur.
EXE'nin normal import tablosunda bulunan `version.dll`, `winmm.dll` veya
`winhttp.dll` yükleme girişi kullanılabilir (`-Entry version|winmm|winhttp`).
Yalnız gecikmeli import yeterli kabul edilmez. Uygun giriş yoksa kurulum
reddedilir; birden çok grafik API/giriş varsa açık seçim gerekir. x86 DX12
ve Vulkan taşıyıcı sınırı korunur. Bu kurallar Windows/GPU çalışma kanıtı
değildir; ilgili gerçek oyun doğrulaması ayrıca yapılmalıdır.

## Git'siz native sürüm başlıkları

Release ve ReleaseDebug x64 MSBuild adımları `tools/write-build-metadata.ps1`
kullanır. Kendi `.git` kaydı olan ağaçta gerçek HEAD, Git arşivi çıkarılmış
ağaçta `SOURCE_REVISION.txt` içindeki tam 40 haneli kimlik kullanılır. Arşiv
ilgisiz bir üst Git ağacının kimliğini almaz; eksik/geçersiz kimlikte eski
sürüm başlıkları değiştirilmeden işlem durur. AMD günlük kaynak hash
sözleşmesi ayrı `write-amd-graphics-source-id.ps1` içinde korunur; kaynak
değişiklikleri doğal olarak içerik hash'ini değiştirir.

Bağımlılık bildirimi mevcut bileşenin sözleşmesiyle aynı olmalıdır. Sürüm
numarası tek başına uyumluluk kanıtı değildir. Yeni ABI için kod, kayıt ve
gerçek Windows/GPU doğrulaması gerekir. Bu kurucu ABI ve dışa aktarma
sözleşmesini kontrol eder; oyun uyumluluğunu ölçmüş gibi sunmaz.

## Günlük ve geri alma

H024 ile aynı oyun mutex'i korunur. `pending.json` canlı dosyalara yazılmadan
önce diske kalıcı olarak kaydedilir. Her işlem anlık dosya envanteri,
`rollback` kopyası, `state-before.json` ve `operation.json` içerir.
İşlemden önce dosyaların değişmediği yeniden doğrulanır. Yazma hatası aynı
çağrıda kurtarılır; süreç kesilirse sonraki çağrı kurtarmayı önce yapar.

İlk kurulum öncesi yedek ile son güncelleme öncesi sürüm ayrıdır. Yeni
`lastTransaction` zinciri son sürüme geri almayı sağlar; eski `generation`
ilk kurulum/kaldırma yedeğinin kimliğini değiştirmez. Bileşen geri alma
yalnız işlemde değişen dosyaları geri getirir. Kullanıcının sonraki INI/JSON
tercihleri ve ilgisiz dosyaları korunur. Değişmiş bir bileşen dosyası sessizce
ezilmez.

## Türkçe kapsamı ve testler

`installer/tr-TR.json` merkezî katalogdur. `localize.py --check`, PowerShell
AST üzerinden kullanıcı mesajı, hata, soru, başlık, dosya seçme filtresi ve
durum metinlerini tarar. `language.Tests.ps1` bütün katalog yer tutucularını
ve Türkçe karakterleri çalıştırır. `language-bootstrap.py` eksik/bozuk dil
modülü ve bilinmeyen anahtarda İngilizce hata dökümü sızmadığını denetler.
Tek sabit Türkçe başlangıç kurtarma iletisi, katalog yüklenemediğinde çalışır.

Güncel testler `tests/README.md` içinde açıklanır. Linux PowerShell sonuçları
Windows PowerShell 5.1, WinForms, GPU, DLL çalıştırma veya oyun testi değildir.
Eski çift motor araçları ve testleri `.txt` tarihçe olarak
`docs/history/packaging-retired` altında korunur. Geçmişin başarılı sonuçları
yeni sürümün başarılı testi diye sayılmaz.
