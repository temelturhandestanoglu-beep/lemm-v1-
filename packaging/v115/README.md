# Lemmylevni 1.1.5 — temiz derleme ve teslim

Bu tarif mühürlü tam 1.1.4 paketini temel alır. Yalnız gerçek kabul kararı ve RED/GREEN/kapalı eşitlik kanıtı bulunan E maddeleri pakete girer. `integration.json` tamamlanıp aynı kaynak commit'ine eklenmeden üretim kapıları açılmaz.

## Bu entegrasyonun kararı

`integration.json.ready=true` sabit girdilerin tamamlandığını belirtir; üretim kabulü değildir. E1–E4 kabul edilmiş tarihsel kararlarına bağlıdır. E2 deneme sayısı `null` kalır ve yalnız exact devam belgesi provenance kaydıyla kabul edilir. E5 iki başarısız denemeden sonra `352bdbeb45d2d97b4d0713a4aed2c7ffef1659f5` ile geri alındı; `e5_included=false`, final E4 testi `--without-dxgi-fence` ve paket varsayılanları SharedFence içermez. E4 tarihsel kararı `d83d98e1f842d57fac0558cc0d33992275ce7b66` olarak korunur; alan temizliği ayrı final kaynak bağlamıdır.

## Sabit girdiler

- Kaynak tabanı: `e5013a88ee12281b31d363ab5cf0125ae170d9ec`; tree `180d3ca838ea4b6e4832f648f0cf26d24f9da370`.
- 1.1.4 tam ZIP SHA-256: `1cf57a85f5168b40b9937cd7f83d452c1c15798589ad6f986f4c4e23bf95faab`.
- Kaynak yolu `/workspace/lemmylevni-src`, dal `work/lemmylevni-1.1.5`; derleme öncesinde bütün değişiklikler commit edilmiş, çalışma ağacı temiz olmalıdır.
- Sürüm `1.1.5`, PE sayısal sürümü `1.1.5.0`, derleme etiketi `release-1.1.5`.
- Araç zinciri `packaging/toolchain/README.md` ve doğrulanmış mevcut araç dosyalarıdır. Kaynak dışındaki çıktı kökü `/tmp/lemmylevni-115-current` kullanılır.
- Son revision ve tree, temiz Git HEAD ve komutun `--revision` girdisinden okunur. Commit içine kendi son hash'ini yazma zorunluluğu yoktur.

## Entegrasyon sözleşmesi

`integration.json` şu alanlar tamamlanana kadar bilerek `ready=false` kalır:

1. `e5_included`: sonuçtan gelen açık boolean. `true`, özelliğin kabul edildiğini belirtir; kullanıcı ayarının varsayılanı yine `false` olur. E5 geri alınırsa `false`, E5 accepted/test satırları kaldırılır ve gerçek gerekçesi `omitted_items` içine yazılır. Üretim Config/read/write, ölçüm suffix ve paket default temizliği de tamamlanmalıdır.
2. Her kabul edilen maddede gerçek `decision_commit`, `acceptance_attempts`, commit içindeki `history_root` ve bu köke göre tam `required_history` listesi.
3. Her final testte tam `arguments`, `result_filename` ve bağımsız beklenen `contract`. Argümanlar `{repo}` ve `{out}` yer tutucularıyla tam kaynak ve yeni çıktı dizinini belirtir. Beklenen sayılar test sonucundan otomatik türetilmez.
4. `contract.equals`, gerçek sonuç JSON'undaki alanları kesin tip/değer ile karşılaştırır. `contract.collections` her dizinin tam sıralı kimliklerini, sayısını ve her vakanın başarı alanlarını belirtir. Sürüm testi JSON'unda vaka dizisi bulunmadığından D için `unittest_log: {"path": "tests.log", "cases": [...]}` kullanılır; gerçek `... ok` satırları, tam test sayısı, `OK` ve sıfır failure/error/skip zorunludur.
5. `base_directory`, yeniden mühür doğrulaması yapılacak açılmış 1.1.4 paketinin mutlak yoludur. `test_install.py` ayrıca bağımsız 1.1.2 ve 1.1.3 tabanlarını alır.

E1 tarihsel kapsamı `cb755caca94290c42fbb71cdf4caa08331b8bd82` ve parent'ında doğrulanır; yalnız menü değiştirme kuralı bütün final 1.1.5 ağacına uygulanmaz. Güncel menü/Config invariantları final testte ayrıca denetlenir. E2 sayaç envanteri E3'ün `GlInputWait`/`GlInputLate` eklerini tanımalı, eski davranış kontrollerini korumalıdır. E4'ün `required` veya `removed` DXGI fence sözleşmesi gerçek E5 sonucuyla uyuşmalıdır.

`items.schema.json`, `run_items.py --terminal` girdisini tanımlar. Bu dosya gerçek tarihsel dosya yollarını ve SHA-256 değerlerini içerir. Şablon, test fixture'ı veya başarı etiketi kabul kanıtı sayılmaz. Önceki kabul raporları ile final kaynakta yeniden koşulan testler ayrı tutulur.

## Çalıştırma sırası

Aşağıdaki örnekler bütün entegrasyon alanları tamamlandıktan, sürüm başlığı ve `tests/test_release_version115.py` ile `tests/test_nr_build_contract164.py` uyarlamaları commit edildikten sonra çalıştırılır. Bütün çıktı dizinleri yeni olmalıdır.

```bash
LMV_REPO=/workspace/lemmylevni-src
LMV_WORK=/tmp/lemmylevni-115-current
LMV_BASE=/workspace/library-files/lemmylevni-1.1.4-20261130/package
LMV_TOOLS=/workspace/lemmylevni-tools
LMV_REV=$(git -C "$LMV_REPO" rev-parse HEAD)

python -B "$LMV_REPO/packaging/v115/run_cpu.py" --repo "$LMV_REPO" --revision "$LMV_REV" --out "$LMV_WORK/final-cpu" --workers 1
python -B "$LMV_REPO/packaging/v115/run_items.py" --repo "$LMV_REPO" --revision "$LMV_REV" --terminal "$LMV_WORK/terminal115.json" --out "$LMV_WORK/final-items" --execute
python -B "$LMV_REPO/packaging/v115/run_native.py" --repo "$LMV_REPO" --revision "$LMV_REV" --tools-root "$LMV_TOOLS" --out "$LMV_WORK/final-builds" --cpu "$LMV_WORK/final-cpu/results.json" --items "$LMV_WORK/final-items/results.json" --execute

python -B "$LMV_REPO/packaging/v115/release.py" assemble --repo "$LMV_REPO" --revision "$LMV_REV" --base "$LMV_BASE" --out "$LMV_WORK/package115" --evidence-out "$LMV_WORK/package-evidence" --builds "$LMV_WORK/final-builds" --cpu "$LMV_WORK/final-cpu/results.json" --items "$LMV_WORK/final-items/results.json"
```

CPU runner mevcut workflow'un 53 grubunu eksiksiz çalıştırır. Dış log/script/receipt dosyaları yanında grubun `runner/tmp` altındaki `.json/.jsonl/.log/.out/.txt/.trace/.csv` sonuçları da `group-evidence/group-XX` altına taşınır. 200.000 baytı geçen ham dosyalar kayıpsız gzip olarak saklanır. Özgün ve saklanan boyut/SHA-256 değerlerini içeren manifestin hash'i grup receipt'ine bağlanır; bütün kopyalar doğrulanmadan geçici grup silinmez. `validate_cpu()` bu manifesti ve bütün dosyaları yeniden doğrular; assembly aynı envanteri paket kanıtına kopyalar. Bu payloadlar `release-only` olarak işaretlidir ve git'e alınmaz; git'teki küçük özet/hash kanıtlarında dosya başına 200 KB ve madde başına 2 MB sınırı korunur. Yeni testler sabit workflow envanterini değiştirmeden final madde runner'ında koşulur.

Native runner tam dokuz tarifi üretir. `--execute` olmadan verilen plan yalnız inceleme içindir. İkinci bir derlemeden nesne aktarımı yoktur. Her rolün yeni çıktı dizini, gerçek derleyici günlüğü, nesne boyut/hash'i ve sıfır önbellek kullanımı doğrulanıp receipt yazılmadan nesne temizliği yapılmaz. Sonrasında `.obj/.o/.pch/.pdb/.ilk/.exp` ara dosyaları silinir; PE ürünleri ve JSON/log kanıtları kalır.

| Tarif | Gerçek clang derleme çağrısı |
| --- | ---: |
| core | 286 |
| nr | 7 |
| native | 46 |
| host | 1 |
| dxgi | 5 |
| d3d9 | 1 |
| opengl32 | 1 |
| daniel-carrier | 1 |
| nr-replay | 1 |
| Toplam | 349 |

Dokuz tarif on owned PE rolü üretir; `present_probe`, native tarifinden gelir. Üçüncü taraf ikililer ve statik kütüphaneler kaynak derlenmiş sayılmaz. E5 kabul edilirse dört x86 ürünü yeniden derlenir; D3D9 ve GL kapalı istek bayt eşitliği gerçek E5 kanıtında bulunmalıdır.

Son mühürlü aday için gerekli çalışma dizinleri açıldıktan ve 112/113 paket yolları kendi mühürleriyle doğrulandıktan sonra:

```bash
python -B "$LMV_REPO/packaging/v115/test_install.py" --repo "$LMV_REPO" --revision "$LMV_REV" --base "$LMV_BASE" --base113 "$LMV_WORK/base113" --base112 "$LMV_WORK/base112" --package "$LMV_WORK/package115" --out "$LMV_WORK/installer-validation" --game-root "$LMV_WORK/game" --temp-root "$LMV_WORK/stage" --support-root "$LMV_WORK/support"
python -B "$LMV_REPO/packaging/v115/test_installer_defaults.py" --package "$LMV_WORK/package115" --pwsh "$LMV_TOOLS/pwsh-7.4.6/pwsh" --out "$LMV_WORK/defaults-validation"
python -B "$LMV_REPO/packaging/v115/release.py" archive --repo "$LMV_REPO" --revision "$LMV_REV" --base "$LMV_BASE" --package "$LMV_WORK/package115" --evidence "$LMV_WORK/package-evidence" --validation "$LMV_WORK/installer-validation" --defaults "$LMV_WORK/defaults-validation" --output "$LMV_WORK/Lemmylevni-1.1.5-Tam.zip" --receipt "$LMV_WORK/full-archive.json"
python -B "$LMV_REPO/packaging/v115/release.py" source --repo "$LMV_REPO" --revision "$LMV_REV" --output "$LMV_WORK/Lemmylevni-1.1.5-Kaynak.zip" --receipt "$LMV_WORK/source-archive.json"
```

Kurucu 24 senaryo ve 102 gerçek PowerShell işlemi ister: altı temiz kurulum, üç tabanın her biri için altı bağımsız yükseltme/yeniden kurulum/geri alma/kaldırma senaryosu. Geri alma tam seçilen önceki sürümü ve sonradan değiştirilen kullanıcı ayarlarını korur. 32 varsayılan/profil vakası son pakette, `--apply-draft-adapter` olmadan çalışır. Arşiv kabulü bu gerçek sonuçları ve log hash'lerini yeniden doğrular.

Tam seçenekler komutların `--help` çıktısındadır. Modeller ve doğrulanmış host fixture'ı, korunmuş mevcut girdilerden gelir; gerekirse `test_install.py --models` ve `--verified-host-fixture` yolları açıkça verilir. Kaynak/baseline/paket girdileri salt okunur kabul edilir. Boş disk hesabı gerçek dosya boyutlarıyla yapılır; test geçsin diye boyut veya mühür kontrolleri atlanmaz.

## Varsayılanlar ve koruma

| Bölüm | Anahtar | Yeni kurulumda değer |
| --- | --- | --- |
| DlssNr | NrPresentWaitCapMs | 100 |
| DlssNr | NrChromaFidelity | 0 |
| Menu | LemmylevniStatusLine | false |
| DlssNr | F5AutoFfxPercent | 0 |
| DlssNr | GlFgInputWaitMs | 0 |

Kurucu yalnız olmayan anahtarı ekler. Mevcut boş/özel değer, harf biçimi, boşluk ve yorum baytları korunur. Model ve üçüncü taraf dosyalar, eski `1.1.4-OKU.md` ve `installer/release114-evidence.json` dahil bütün izin verilmeyen değişiklikler reddedilir. `experimental-instructions.md` iş emrindeki bölümü aynen içerir; geri alınan maddelerin yalnız ilgili tablo satırı çıkarılır.

## Teslim

Üyeler normal ZIP'ten boyut, mod ve SHA-256 ile yeniden okunur. `SHA256SUMS.txt` gerçek son `Lemmylevni-1.1.5-Tam.zip` ve `Lemmylevni-1.1.5-Kaynak.zip` dosyalarından üretilir; `1.1.5-OKU.md` mühürlü paketten alınır. Yayın kimliği `lemmylevni-1.1.5`, prerelease, başlık `Lemmylevni 1.1.5 (deneysel)` olur. Remote yayın ve dokümantasyon güncellemeleri bu yerel runner'ların işi değildir.

CPU, yazılım Vulkan, Linux PowerShell ve Windows hedefli çapraz derleme ayrı kanıtlardır. Bu tarifin varlığı herhangi bir testin geçtiğini göstermez. Windows, fiziksel GPU ve oyun testi yapılmadı.
