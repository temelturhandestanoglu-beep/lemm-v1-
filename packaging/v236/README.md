# 2.3.6 paket üretim sözleşmesi

Bu tarif teslim edilmiş tam **2.3.1** paketini kullanır. ANR, MFG, model seçimi ve kullanıcı dosyası koruma davranışını devralır. Yedi yeni ikiliyi aynı temiz kaynak revizyonuna bağlar. Son ZIP, üretilen kurulum ağacı tam kurulum matrisini geçtikten sonra oluşturulur.

## Zorunlu girdiler

- `Lemmylevni-2.3.1-final.zip`: 347284192 bayt, SHA-256 `e64bfb5a10e6c6c5aae0b528ce7d4463093fa1a7b6ef02eda9e31f9fdc7d4dde`.
- Tamamlanmış işlevlerle birlikte temiz commit'e alınmış kaynak. `OptiScaler/resource.h` tam `2.3.6` ve `final` olmalıdır. Bu tarif kaynak sürümünü değiştirmez.
- Aynı commit'ten core, NR runtime, x64 helper host, x86 dxgi/d3d9/opengl32 ve Daniel FFX kopyalama DLL'i derlemeleri. Her derleme için `build-result.json`, core ve NR için ayrıca tam `source-manifest.json` gerekir.
- O kaynakta bulunan gerçek `.github/workflows/birim-testleri.yml` run adımlarının tamamı için yeni CPU kanıtı. AL2, NR ve FG testleri workflow'a eklendiğinde runner ve gate bunları dinamik olarak dahil eder. Tarihsel 2.3.1 kanıtı yeni kaynak testi yerine geçemez.
- Kaynak snapshot'ında `docs/releases/2.3.6/` altında gözden geçirilmiş `OKU.md`, `OLCUM.md`, `SOURCE-RECOVERY.md`, `KNOWN-LIMITATIONS.md`, `2.3.6-YENILIKLER.md`, `FG-UYUMLULUK.md`, `DANIEL-KURULUM.md`. Eksik veya snapshot'tan farklı belge kabul edilmez.

2.3.6 kaynak commit'i, ikili SHA'ları ve başarı değerleri burada sabitlenmiş varsayımlar değildir. Üretim sırasında gerçek girdilerden alınır ve yeniden hesaplanır.

## Komutlar

Güncel CPU kanıtını paket ve kaynak dışındaki yeni bir dizine üretin:

```sh
python3 -B packaging/v236/run_cpu.py --out /absolute/new-cpu-evidence
```

Derleme dizinlerinin her biri kendi ikilisini ve `build-result.json` dosyasını içermelidir. NR runtime yolu `MochizukiNrRuntime.dll`, host yolu `OptiScalerDx9Host.exe`, proxy adları `dxgi.dll`, `d3d9.dll`, `opengl32.dll` olur.

Daniel kopyalama DLL'ini diğer ikililerle aynı kaynak commit'inde ve aynı sabitlenmiş Windows araçlarıyla derleyin.

```sh
python3 -B packaging/v236/carrier.py \
  --tools-root /absolute/pinned-tools \
  --out /absolute/build/daniel-carrier
```

```sh
python3 -B packaging/v236/build.py \
  --base-zip /absolute/Lemmylevni-2.3.1-final.zip \
  --core /absolute/build/core \
  --nr-runtime-build /absolute/build/nr \
  --host-build /absolute/build/host \
  --dxgi-proxy-build /absolute/build/dxgi \
  --d3d9-proxy-build /absolute/build/d3d9 \
  --opengl32-proxy-build /absolute/build/opengl32 \
  --carrier-build /absolute/build/daniel-carrier \
  --tests /absolute/new-cpu-evidence/results.json \
  --out /absolute/new-Lemmylevni-2.3.6-final
```

Son ağaç üzerinde gerçek PowerShell kurulum/upgrade/repair/rollback/uninstall matrisini ayrı bir çıktı dizininde çalıştırın. `--base` tam olarak doğrulanmış ZIP'ten çıkarılmış 2.3.1 ağacıdır. Bu matris oyun yerine sentetik PE dosyaları kullanır; fiziksel GPU/oyun yürütmesi iddia etmez.

```sh
python3 -B packaging/v236/test_install.py \
  --package /absolute/new-Lemmylevni-2.3.6-final \
  --base /absolute/extracted/Lemmylevni-2.3.1-final \
  --pwsh /absolute/pwsh \
  --out /absolute/new-installer-evidence
```

Default upgrade baz sürümü 2.3.1'dir. Önceki 1.6.4, 2.0.0, 2.1.0, 2.2.0 candidate.4 ve 2.3.0 final için hash-pinned kapılar `--base-version` ile korunur. Yeni kaynakla matris tamamlanmadan assembly metadata'sındaki `installer_tested=false` değiştirilmez; dış kanıt final paket SHA'sına bağlanır.

Matris `results.json` yanında ayrı bir `receipt.json` üretir. Bu kayıt test edilen paketin manifest/critical/tüm dosya envanteri kimliğini ve her gerçek PowerShell komut günlüğünün boyut/SHA değerini bağlar. Orijinal matris sonucu veya test edilen paket değiştirilmez. Geliştirme için seçilmiş bir vaka altkümesi final teslim kapısından geçemez.

Tam 34 vakalık, 2.3.1 yükseltmesini kapsayan kanıttan sonra tek installer ZIP'ini üretin:

```sh
python3 -B packaging/v236/finalize.py \
  --package /absolute/new-Lemmylevni-2.3.6-final \
  --installer-evidence /absolute/new-installer-evidence \
  --out /absolute/new-delivery
```

Yeni teslim dizini `Lemmylevni-2.3.6-final.zip`, `delivery-receipt.json` ve doğrulanmış dış kurulum kanıtlarını içerir. ZIP her dosyası yeniden açılarak byte/SHA denetiminden geçer; sıra/zaman/dosya kipleri sabittir. Sonuç, test edilen paket envanterine ve gerçek kaynak snapshot'ına bağlıdır. Aynı baytları taşıyan eski bir proxy için uygulanamayan mixed-version vakası açıkça saklanabilir; core mutlaka yeni olmalıdır. Çıkışın zaten bulunması veya testten sonra paketin değişmesi üretimi durdurur.

Tam kaynak geçmişi bulunan temiz checkout için ayrıca okunabilir ve çevrimdışı geri kurulabilir kaynak ZIP'i:

```sh
python3 -B packaging/v236/source_archive.py \
  --repo /absolute/frozen-source \
  --revision ACTUAL_FULL_40_HEX_COMMIT \
  --out /absolute/new-source.zip
```

Bu komut aynı 2.3.6 header/snapshot kapısını, gerçek Git tree ve standalone bundle kontrollerini kullanır. Geçmişi eksik/shallow checkout'tan tam geçmiş varmış gibi arşiv üretmez. Arşivin `restore.py` betiği boş bir hedefte dosya, commit, tree ve bundle kimliklerini çevrimdışı doğrular.

## Korunan sahiplik ve tarihçe

Yakın baz paketin kimliği 2.3.1'dir. Kurucunun tarihsel 1.6.4 kaynak ve paket kimliği `installer_origin`, `base_installer_source_revision` ve `installer_base_package_sha256` alanlarında korunur. Yeni `Tarihsel/2.3.1` alanı, üzerine yazılacak önceki metadata ve belgelerin tam baytlarını saklar; eski tarihçe ve eski evidence ağaçları değişmez.

Altı canlı kurucu metninde yalnız `2.3.1 → 2.3.6` byte değişimi, layout'ta yalnız üç gerçek proxy SHA yenilemesi kabul edilir. Mevcut model keşfi/seçimi, kullanıcı host/model/cache/settings koruması, bütün sabit ANR B20, MFG 1.7.2, Intel ve Streamline dosyaları korunur. Değişiklik listesi dışındaki tek bir dosyanın kaybolması, değişmesi veya ek bir yönetilmeyen dosya gelmesi doğrulamayı durdurur.

Kurucu, Daniel NR için kopyalama DLL'ini ve SHA-256 dosyasını mevcut yönetilen `OptiScaler/DanielMFG/carrier/` yoluna ekler. Kullanıcı, NeuralHub v0.10 hostunu ve modellerini mevcut `DanielMFG` dizininde yönetir. Kurulum matrisi kopyalama DLL'inin ve SHA-256 dosyasının kurulumunu, yeniden kurulumunu ve kaldırılmasını kontrol eder.

## Hedefli kontrol

```sh
python3 -B -m unittest discover -s packaging/v236 -p 'test_*.py' -v
```

Bu testler arşiv, kaynak ve sürüm kimliğini, kurucunun hangi dosyaları değiştirebildiğini, CPU kayıtlarını, kaynak ZIP'inin çevrimdışı geri yüklenmesini ve final ZIP bütünlüğünü denetler.
