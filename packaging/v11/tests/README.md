# 1.1 kurulum doğrulamaları

Bu testler üretim PowerShell dosya işlemlerini çalıştırır. Sentetik oyun PE
başlıkları yalnız mimari algılaması içindir. Model ağırlıkları ve Windows model
çıkarıcısı için test kopyasında sınırlandırılmış örnekler kullanılır; üretim
betiğine istisna veya test bayrağı eklenmez. Linux PowerShell sonucu Windows,
GPU, oyun veya sinir ağı çıkarım testi sayılmaz.

`profile.Tests.ps1`: bağımsız NR / XeMFG profilleri, kullanıcının ayarlarını
koruyan otomatik profil, eski motor anahtarlarının göçü ve geçersiz kayıtların
hiç yazılmadan reddedilmesi.

| Test | Kapsam |
|---|---|
| `test_templates.py` | INI menü bölümü ve Türkçe varsayılan dil göçü |
| `entrypoints.py` / `entrypoints.Tests.ps1` | x64 DX9/OpenGL seçimi, doğrudan importlu Vulkan yükleme girişleri, gecikmeli import reddi, eski yerleşim kayıtları, bileşen hedefi ve yedek kapsamı |
| `test_native_metadata.py` | Native MSBuild çağrı sözleşmesi; PowerShell varsa Git'siz arşiv kimliği, ilgisiz üst Git ağacı ve geçersiz kimlikte sıfır yazma |
| `test_observer_component.py` | Eksik gözlemcinin temel kuruluma bağımlılık olmaması, ayrı runtime bileşeni, gerçek dosya kimliği şartı, x86/DLL/bozuk PE reddi; sentetik PE dosyaları yürütülmez |
| `filesystem.py --faults` | Gerçek runtime/köprü dosyaları, x64/x86 yerleşimleri, seçilen proxy'nin özgün baytlarını geri yükleme, desteklenmeyen API reddi, aynı oyun kilidi; DXGI/DX9/OpenGL/Vulkan yükleme girişinde beş kesinti noktası |
| `components.py --faults` | Bağımsız güncelleme, önceki sürüm zinciri, hash/mimari/ABI/dışa aktarma/path/ZIP reddi, ayar koruma, kaldırma, yükseltme ve kesinti kurtarma |
| `model-recovery.py` | Yerel model hazırlama, INT4 kurtarma, bozuk sonuç reddi ve bağımsız model bileşeni ekleme/geri alma |
| `receipt-validator.cpp` | Gerçek kurucu receipt'i üzerinde üretim C++ `VerifyMochi` sözleşmesi; sıradan runtime dosyalarında gerçek SHA-256 |
| `exports.Tests.ps1` | Gerçek devralınan DLL/EXE dışa aktarma sözleşmelerinin sabit kimlikleri |
| `pe-role.Tests.ps1` | Doğru mimari/dışa aktarma listesine rağmen yanlış COFF DLL/EXE rolünün reddi |
| `test_installer_target.py` | Kurulum/güncellemede .exe adlı DLL ve çalıştırılabilir-image bayrağı eksik PE reddi; eski rol için kurtarma yolunun açık kalması |
| `test_installer_legacy_recovery.py` | Değiştirilmemiş 1.4.0 paketinin gerçekten oluşturduğu state/journal/yedek üzerinde geri alma, kaldırma ve kesinti kurtarma; hedef hash ve yedek envanter korumaları. `PWSH` ve `LEMMYLEVNI_LEGACY_PACKAGE` gerekir; yoksa açıkça atlanır |
| `component-contract.Tests.ps1` | Bileşen kimliğinin sıralamadan bağımsızlığı, güvenli hedef yolları ve kullanıcı ayarı koruması |
| `language.Tests.ps1` | Bütün Türkçe yer tutucuların çalışması ve Unicode denemesi |
| `language-bootstrap.py` | Dil modülü/katalog/anahtar eksikken Türkçe hata, ham İngilizce exception sızıntısının olmaması |
| `../localize.py --check` | PowerShell AST ile metin kapsamı ve merkezî katalog anahtarları |

`receipt-validator.cpp` OpenSSL libcrypto ile sıradan dosyaların gerçek
SHA-256 kimliğini hesaplar. Model kurtarma testi, NVIDIA ağırlıkları yerine
yalnız üç açık ve küçük test materyalini kabul eden açık bir bayrak kullanır.
Bu uyarlama sadece model dosyaları içindir; runtime hash doğrulaması gerçek
baytlar üzerinde yapılır. Çıkarıcı ve INT4 dönüştürücü test kopyasında
betiklerle değiştirilir. Bu sınırlar test raporuna yazılır.

`components.py` aday DLL'lerde gerçek devralınan PE dosyasının sonuna inert bir
deneme eki koyarak dosya kimliğini değiştirir. Bu DLL'ler yüklenmez. Test,
çekirdek algoritmanın değil sürüm geçişi ve dosya sözleşmesinin kanıtıdır.

Tekrarlanabilir temel komutlar:

```text
python packaging/v11/localize.py --pwsh <pwsh-yolu> --check
python packaging/v11/tests/entrypoints.py --source <kaynak> --pwsh <pwsh-yolu> --output <yeni-kanıt-klasörü>
python -m unittest discover -s packaging/v11/tests -p "test_native_metadata.py" -v
python packaging/v11/tests/filesystem.py --package <paket> --pwsh <pwsh-yolu> --output <yeni-kanıt-klasörü> --faults
python packaging/v11/tests/components.py --package <paket> --pwsh <pwsh-yolu> --output <yeni-kanıt-klasörü> --faults
python packaging/v11/tests/model-recovery.py --package <paket> --pwsh <pwsh-yolu> --output <yeni-kanıt-klasörü>
python packaging/v11/tests/language-bootstrap.py --package <paket> --pwsh <pwsh-yolu> --output <yeni-kanıt-klasörü>
```

`entrypoints.py` PowerShell bulunamazsa yalnız 45 PE girdisini hazırlar ve
`skipped_missing_dependency` kaydeder; üretim PowerShell'i yürütülmüş saymaz.
`test_native_metadata.py` aynı durumda XML derleme çağrısını denetler, davranış
testlerini açıkça atlar. Kaynak denetimi, gerçek kurulum/güncelleme/geri alma
testlerinin yerine geçmez. `filesystem.py` ve `components.py` güncel kurucu
dosyalarını içeren doğrulanmış bir test paketiyle çalıştırılmalıdır.

Yeni x64 seçimleri `-Entry dx9`, `-Entry opengl` veya destekli Vulkan yükleme
girişidir (`version`, `winmm`, `winhttp`). Vulkan girişinin EXE'nin normal import
tablosunda bulunması gerekir; yalnız gecikmeli import kabul edilmez. Birden çok
grafik yolu/giriş bulunduğunda otomatik seçim yapılmaz. Var olan kurulumun seçimi
yeniden kurulumla sessizce değişmez. x86 için `-X86Api` ve DX12/Vulkan sınırı korunur.

Oyun, Windows PowerShell 5.1, Windows dosya seçme penceresi, GPU senkronizasyonu,
gerçek FPS/gecikme veya görsel kalite bu ortamda çalıştırılmadı. Başarılı CPU
ve dosya testleri bu alanlarda başarı iddiasına dönüştürülmez.

## Yeniden derlenen 64 bit yardımcı host

`test_helper_host.py`, yeni host için dosya adı, tam SHA-256, 40 haneli kaynak kimliği ve AMD64 EXE rolünü gerçek PE ayrıştırıcısıyla denetler. Sentetik PE dosyaları yalnız ayrıştırıcı girdisidir; çalıştırılmaz.

`helper-host.py --package <temel-paket> --helper-host <OptiScalerDx9Host.exe> --helper-revision <tam-commit> --pwsh <pwsh> --output <ayri-cikti>` gerçek, sabit özetli üç x86 proxy ile eski ve yeni yardımcı host baytlarını kullanır. Üretim PowerShell doğrulaması; açık yeni kimliği, eski pin geri dönüşünü, kaynak/rol/yol/özet/boyut uyuşmazlıklarını ve critical/payload/BUILD-INFO/component tutarlılığını sınar. Hiçbir hash, PE veya dosya sistemi API'si değiştirilmez. Bu denetim bir Windows süreç/oyun çalıştırması değildir.

Paketleyici girdileri `--helper-host`, `--helper-host-sha256` ve `--helper-host-revision` birlikte verilmelidir. Verilmezse yalnız önceki sabit kimlikli yardımcı host alınır. Yeni hostun kimliği `helper_host` kaydıyla açıklanır; x86 proxy DLL pinleri değişmez. Paket metadata'sı `delivery_type=development`, `windows_gpu_verified=false` olarak kalır.
