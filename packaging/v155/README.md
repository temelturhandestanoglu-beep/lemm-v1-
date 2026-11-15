# 1.5.5 paketleme

Girdi ZIP'i salt okunur kullanılır. SHA-256 sabittir:
`f3b9895954f0c6c2ace5e5d674dc3cbcda29b7ff85770a17a8f213e74f516d5f`.
Çıktı yolu mevcutsa işlem reddedilir. Haricî dosyalar indirilmez.

```sh
python packaging/v155/build.py \
  --base-zip /inputs/Lemmylevni-1.5.1.zip \
  --optiscaler /inputs/OptiScaler.dll --build-result /inputs/build-result.json \
  --replay /inputs/NR-TEKRAR.exe --replay-build-result /inputs/replay-build.json \
  --source-revision FULL_40_CHARACTER_COMMIT \
  --payload-root /inputs/vendor --payload-lock /inputs/payload-lock.json \
  --test-report /inputs/current-test-report.json --out /outputs/Lemmylevni-1.5.5
```

Derleme raporunda `source_revision`, `sha256` ve varsa `passed` bulunur.
Yayın paketinde aynı commit'ten yeni `NR-TEKRAR.exe` ve derleme raporu gereklidir.
Tüm eski NR-TEKRAR.exe kopyaları değiştirilir ve Olcum-Araclari altına da konur.
Yalnız açıkça `build-result.fixture: true` olarak işaretlenmiş kurucu deneyleri
bu aracı vermeden paketlenebilir; BUILD-INFO bu durumu ayrıca işaretler.
Test raporunun `source_revision` alanı da aynı tam commit ve `passed` alanı `true`
olmalıdır; aksi halde çıktı üretilmez. Rapor kendi doğrulama kapsamını ve bekleyen
fiziksel GPU denetimlerini ayrıca belirtir. Mochizuki yeniden
derlenmişse `--mochizuki` ve `--mochizuki-build-result` birlikte verilir; aksi halde
1.5.1'deki Mochizuki binary'si ve kendi kaynak kimliği korunur.

Payload kilidi `schema: 1` ve üç dizi taşır:

- `artifacts`: `id`, `version`, `source_url`, `sha256`; isteğe bağlı `archive`
  payload köküne göre arşiv yoludur. Verilmişse arşiv hash'i de doğrulanır.
  ANR kimliği `anr`, sürümü `V.B15` ve arşiv hash'i
  `717e93b3e63cb08dbaf6240cd585bae94d498c2749d8603d800d17ad97ef9e41` olmalıdır.
  Streamline kimliği `streamline` olur; sürümü ve arşiv hash'i resmî girdiden alınır.
- `files`: her kayıt `source`, `destination`, `artifact`, `sha256` içerir.
  `source` payload köküne göre dosya yoludur. `destination` x64 çalışma zamanına
  göre yoldur. ANR: `OptiScaler/custom/Apex Neural Rendering FG/dlssg/...`;
  Streamline: `OptiScaler/streamline/sl.*.dll`.
- `licenses`: `files` ile aynı alanlar; `destination` genellikle `Licenses/...`.
  ANR ve Streamline için en az bir lisans veya dağıtım bildirimi gerekir.

ANR'nin DLL, INI, JSON, program, adapter, kernel ve portable kernel dosyaları
kilide dahil edilir. Streamline'ın üretim x64 `sl.interposer`, `sl.common`,
`sl.dlss_g`, `sl.reflex`, `sl.pcl` ve Streamline'ın kendi `nvngx_dlssg.dll` dosyaları
gereklidir. Streamline DLL'i, ayrı custom klasöründeki ANR DLL'ini değiştirmez.
Debug DLL'leri seçilmez. ANR V.B15 yalnız USER32 ve KERNEL32 import eder;
Streamline'ın MSVCP140/VCRUNTIME140/VCRUNTIME140_1 gereksinimi için aşağıdaki
Microsoft ön koşulu pakete konulur.

Kilit ayrıca `prerequisites` dizisi içerir. Tek kayıt `id: vc-runtime-x64`,
`artifact: vc-runtime-x64`, `source`, `destination: prerequisites/VC_redist.x64.exe`,
`sha256` ve `minimum_version` (dört sayılı sürüm) alanlarını taşır. Aynı kimlik
`artifacts` içinde Microsoft'un sabit resolved URL'si, sürümü ve SHA-256'sıyla
bulunur. EXE'nin içindeki bootstrapper x86 olabilir; yüklenen çalışma zamanı x64'tür.
Kurucu HKLM Registry64 altındaki Installed/Version bilgisini denetler. Eksik/eski
sürümde paket hash'ini ve geçerli Microsoft Authenticode imzasını doğrular, normal
UAC ile `/install /passive /norestart` çalıştırır. 0 başarı, 3010 yeniden başlatma
gereksinimidir. Başarısızlık oyun dosyalarına yazmadan durur. TANI, geri alma ve
kaldırma sistem ön koşulunu çalıştırmaz. Linux kurucu testinde EXE çalıştırılmaz;
karar ve sonuç yardımcıları gerçek PowerShell ile ayrı sınanır.

Kurucu hem x64 hem x86 oyun için aynı x64 runtime haritasını kopyalar; x86'daki
kök `OptiScaler64` olur. Böylece ANR ve Streamline yalnız arşivde bulunmaz,
kurulur ve işlem günlüğünün geri alma/kaldırma kapsamına girer. Mevcut ANR INI'si
korunur; kurulu bileşen kaydı bu gerçek dosyanın kimliğini taşır.

`installer/release-manifest.json` güncel dosya ve runtime kimliklerini taşır.
`runtime-files.txt`, bileşen kataloğu ve kritik dosya hash listesi gerçek dosyalardan
türetilir. Önceki BUILD-INFO, payload, test raporu ve sürüm notları `Tarihsel/1.5.1`
altına ayrılır. Güncel BUILD-INFO eski test başarılarını miras almaz.

```sh
python -m unittest discover -s packaging/v155/tests -v
python packaging/v155/test-release.py --package /outputs/Lemmylevni-1.5.5 \
  --base /inputs/unpacked/Lemmylevni-1.5.1 --pwsh /usr/bin/pwsh \
  --out /outputs/installer-evidence
```

İkinci komut gerçek PowerShell kurucusunu ve gerçek dağıtım DLL'lerini kullanır.
Oyun EXE'leri yalnız PE ayrıştırma örnekleridir; çalıştırılmaz. x64/x86 fresh,
tekrar kurulum, ayar koruma, yükseltme/geri alma, eksik/bozulmuş ANR reddi sınanır.
PowerShell bulunmayan yerelde bu kontrol yapılmış sayılmaz. CI tarifi
`installer-ci.yml` içindedir. Önce geçmiş kaynak kontrollerini ve kapsamını bildiren
test raporuyla aday oluşturulur;
kurucu testinin sonucu son rapora alındıktan sonra yeni bir çıktı yoluna yeniden
paketlenir ve bütünlük doğrulaması tekrarlanır.

```sh
python packaging/v155/build.py source --repo /source/repository \
  --source-revision FULL_40_CHARACTER_COMMIT --out /outputs/Lemmylevni-1.5.5-Kaynak.zip
```

Kaynak ZIP'i tam commit'teki Git tarafından izlenen dosyaları, taşınabilir
`SOURCE_REVISION.txt`, tam dosya hashli `SOURCE-IDENTITY.json` ve Git olmadan
çalışan derleme araçlarının beklediği `SOURCE-SHA256.json` kaydını içerir. Eski
izlenen kimlik dosyaları yeniden kullanılarak sürüm etiketlenmez. Kaynak tüketicisi
`tools/build-nr-replay-cross.py:checked_sources` arşivden çıkarılan gerçek dosyalarla
regresyon testinde çalıştırılır. Kirli çalışma kopyası kaynak diye eklenmez.
