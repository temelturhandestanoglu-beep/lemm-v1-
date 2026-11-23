# 2.3.6 paket üretim sözleşmesi

Bu tarif doğrudan teslim edilmiş tam **2.3.1** paketini kullanır. Eski 1.6.4 bazına dönmez; ANR, MFG, model alias/seçim ve kullanıcı dosyası koruma yamalarını yeniden uygulamaz. Altı yeni ana ikiliyi gerçek, temiz ve tek kaynak revizyonuna bağlar. Tek tam installer ağacı üretir; final ZIP ve kurulum kabul kanıtı ayrı aşamadır.

## Zorunlu girdiler

- `Lemmylevni-2.3.1-final.zip`: 347284192 bayt, SHA-256 `e64bfb5a10e6c6c5aae0b528ce7d4463093fa1a7b6ef02eda9e31f9fdc7d4dde`.
- Tamamlanmış işlevlerle birlikte temiz commit'e alınmış kaynak. `OptiScaler/resource.h` tam `2.3.6` ve `final` olmalıdır. Bu tarif kaynak sürümünü değiştirmez.
- Aynı commit'ten core, NR runtime, x64 helper host ve x86 dxgi/d3d9/opengl32 derlemeleri; gerçek `build-result.json` raporları; core ve NR için tam `source-manifest.json` sidecar'ları.
- O kaynakta bulunan gerçek `.github/workflows/birim-testleri.yml` run adımlarının tamamı için yeni CPU kanıtı. AL2, NR ve FG testleri workflow'a eklendiğinde runner ve gate bunları dinamik olarak dahil eder. Tarihsel 2.3.1 kanıtı yeni kaynak testi yerine geçemez.
- Kaynak snapshot'ında `docs/releases/2.3.6/` altında gözden geçirilmiş `OKU.md`, `OLCUM.md`, `SOURCE-RECOVERY.md`, `KNOWN-LIMITATIONS.md`, `2.3.6-YENILIKLER.md`, `FG-UYUMLULUK.md`, `DANIEL-KURULUM.md`. Eksik veya snapshot'tan farklı belge kabul edilmez.

2.3.6 kaynak commit'i, ikili SHA'ları ve başarı değerleri burada sabitlenmiş varsayımlar değildir. Üretim sırasında gerçek girdilerden alınır ve yeniden hesaplanır.

## Komutlar

Güncel CPU kanıtını paket ve kaynak dışındaki yeni bir dizine üretin:

```sh
python3 -B packaging/v236/run_cpu.py --out /absolute/new-cpu-evidence
```

Derleme dizinlerinin her biri kendi ikilisini ve `build-result.json` dosyasını içermelidir. NR runtime yolu `MochizukiNrRuntime.dll`, host yolu `OptiScalerDx9Host.exe`, proxy adları `dxgi.dll`, `d3d9.dll`, `opengl32.dll` olur.

```sh
python3 -B packaging/v236/build.py \
  --base-zip /absolute/Lemmylevni-2.3.1-final.zip \
  --core /absolute/build/core \
  --nr-runtime-build /absolute/build/nr \
  --host-build /absolute/build/host \
  --dxgi-proxy-build /absolute/build/dxgi \
  --d3d9-proxy-build /absolute/build/d3d9 \
  --opengl32-proxy-build /absolute/build/opengl32 \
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

Daniel'ın mevcut v0.10 setup companion ZIP'i ve user-owned runtime/model sözleşmesi aynen taşınır; setup çalıştırılmaz, runtime kuruldu veya model sağlandı kaydı üretilmez. Daniel NR için yeni yönetilen copy-carrier/helper gerektiğinde bunun build rolü, sahipliği, kurulum yolları ve geri alma testleri ayrı açık sözleşmeyle eklenmelidir. Bu genişletme henüz bu tarifte varsayılmaz.

## Hedefli kontrol

```sh
python3 -B -m unittest discover -s packaging/v236 -p 'test_*.py' -v
```

Bu küçük testler arşiv/pin, değişmeyen dosyalar, kaynak/sürüm, kurucu derivation, yeni CPU komutlarının çalıştırılması, kaynak ZIP'inin bağımsız geri yüklenmesi, ZIP bütünlüğü ve tam kurulum kanıtı reddetme sınırlarını denetler. Gerçek altı ürün build'i, tam installer matrisi ve native driver/GPU yürütmesi yerine geçmez.
