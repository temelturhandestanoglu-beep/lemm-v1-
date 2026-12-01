# A4 — 32-bit DX11 paylaşılan fence

Controller kapsam notu: Aşağıdaki kayıt uygulayıcının önkoşul incelemesi evresine aittir. E5 işlevi uygulanmadı. Rapor commit’i, zorunlu tam CPU kabulü ve uzak yama doğrulaması ayrı controller kayıtları/checkpoint ile izlenir; aşağıdaki sıfır CPU/commit sayıları bu önkoşul incelemesinin kapsamını belirtir.

**Durum** — Önkoşul yokluğu nedeniyle maddenin tamamı durduruldu. Üretim değişikliği 0 dosya, test değişikliği 0 dosya, uygulama denemesi 0. A4 kaynak commit'i ve yaması oluşmadı.

## Kaynak ve engel

Sabit çalışma ağacı `/workspace/lemmylevni-src`, dal `work/lemmylevni-1.1.6`. Kabul edilmiş HEAD `137f4965e23b41416d7e2c714b30713b1f2f0129`, ağaç `0b6f44328ff8c671bc65382090da2b5b7269d07d`.

| Git geçmişi | Commit | Ağaç |
|---|---|---|
| E5'in ebeveyni E4 | `d83d98e1f842d57fac0558cc0d33992275ce7b66` | `d8fab99289192a010777de9cad01fba1030da5f0` |
| İş emrindeki E5 | `2c0f3bcf97ff03763f65b6d6f23a6b64855c8596` | `03dd36dcba2a38343f7274d21cd5f186615cb5fa` |
| E5 revert | `352bdbeb45d2d97b4d0713a4aed2c7ffef1659f5` | `d8fab99289192a010777de9cad01fba1030da5f0` |
| Revert sonrası ayrı E4 temizliği | `35333cc6eecccb3d3a2b33b0cb436d7687a34978` | `2a456e8e80c2f04c3706114baca543d2379fc09c` |

E5, `OptiScaler/menu/menu_common.cpp:11551` ve `:11553` satırlarında sırasıyla `ctx.config->DxgiX86SharedFence.value_or_default()` ve `ctx.config->DxgiX86SharedFence=sharedFence` ekliyor. Kabul edilmiş tabanda ilgili menü konumu `OptiScaler/menu/menu_common.cpp:11551–11552`. E5'in ihtiyaç duyduğu `Config::DxgiX86SharedFence` üyesi E4'ten mirastı. Temizlik commit'i aşağıdaki satırları kaldırdı. E4 ile E5 arasında bu üç dosyanın Git blobları aynı.

| Mevcut kaynak konumu | Kaldırılan içerik | E5 sürümündeki satır |
|---|---|---|
| `OptiScaler/Config.h:336–337` | `CustomOptional<bool> DxgiX86SharedFence { false };` | `337` |
| `OptiScaler/Config.cpp:551–552` | `DxgiX86SharedFence.set_from_config(readBool("DxgiX86", "SharedFence"));` | `552` |
| `OptiScaler/Config.cpp:1895–1896` | `ini.SetValue("DxgiX86", "SharedFence", GetBoolValue(Instance()->DxgiX86SharedFence.value_for_config()).c_str());` | `1897` |
| `OptiScaler/telemetry/LemmylevniMeasure.cpp:142–143` | `DX11-32 fence açık/kapalı` ölçüm son eki | `143` |

E5'in tam farkı 5 üretim, 4 fixture ve 14 tarihsel kanıt dosyası içeriyor. Yetkili E5 cherry-pick'i ile `host.cpp` yerel kopya düzeltmeleri, menünün başvurduğu eksik üyeyi geri getiremez. Üye erişimindeki derleme engeli kaynak incelemesiyle çıkarıldı. Bir derleyici çalıştırılmadı. İş emrindeki kapsam gereği E4 alanını, INI bağlantılarını ve ölçüm ekini geri getiren bir değişiklik yapılmadı.

## Blob kimlikleri

| Kaynak | Kabul edilmiş taban | Tarihsel E5 |
|---|---|---|
| `OptiScaler/Config.h` | `9edb2b4515f5722b53963d54bbf60eb21f55ad9f` | `e58b031f6e5ac1713f29f8c7089db48465237c18` |
| `OptiScaler/Config.cpp` | `46c1f8f29557f82e53695c1449c3f5407463a857` | `edc9b7e30912d2d7dd6351f87e2b2c392bc6f352` |
| `OptiScaler/telemetry/LemmylevniMeasure.cpp` | `363246919da0ccb1a0d0d7d4d01e439ae7ba98e5` | `10ad30af67982f11ce42662906c4872badb13591` |
| `OptiScaler/menu/menu_common.cpp` | `45ae8cd7be0d51021c06c0522a7bf5390c7bd096` | `b614f12a7f7b7d853d5fdab291f75faed0a53f2f` |
| `tools/dx9-x86/bridge.h` | `d37e962ae508dd951caf3fbacacd5b360b3f1459` | `894ecb877a515340d39962213c6aefa04241146c` |
| `tools/dx9-x86/dx9_wire.h` | `ac9af4222b592e20a361866031ca8ee30d887420` | `be1e04fa481b8fd45b73638000052f5073f52ca0` |
| `tools/dx9-x86/host.cpp` | `541890b0eb135aa10349a4121cfc71289aaaa800` | `4481893040175236a856cb38afb5c183f15b12c2` |
| `tools/dx9-x86/proxy_dxgi.cpp` | `6812ad63348d985a56c81cac2c5854685ae4a92c` | `2391c0e22fc2fe6251088398f2a25ebe10376b79` |

## Okuma kanıtı

Tam komutlar, çıkış kodları ve çıktılar `/tmp/lemmylevni116-evidence/A4/source-readback.txt` içinde. Kanıt 22.561 bayt, SHA-256 `42f8a69883511e9a92962a3305f73cd13a607edc3c641fa59aa5b646734f71d0`.

| Çalıştırılan denetim | Çıkış | Bulgusu |
|---|---|---|
| `git status --short --branch`, `git rev-parse HEAD HEAD^{tree}` | 0 | Kabul edilmiş dal, commit ve ağaç. Çalışma ağacında değişiklik yok. |
| `git show --no-patch` ve `git for-each-ref --contains <E5>` | 0 | Commit kimlikleri ile ebeveynleri ve E5'in yerel `work/lemmylevni-1.1.5` geçmişindeki yeri doğrulandı. |
| `git merge-base --is-ancestor <cleanup> <base>` | 0 | Temizlik kabul edilmiş tabanın atası. |
| `git diff --exit-code <E4> <revert>` | 0 | Revert ve E4 ağaçlarının farkı boş. |
| `git diff-tree --no-commit-id --name-status -r <E5>` | 0 | 23 dosya. `Config.h`, `Config.cpp` ve `LemmylevniMeasure.cpp` listede yok. |
| Üç dosyayı sınırlayan `git diff --exit-code <E4> <E5> -- …` | 0 | Aradaki fark boş. |
| Üç dosyayı sınırlayan `git show --format= --unified=2 <cleanup> -- …` | 0 | Üyenin, INI okuma ve yazmanın, ölçüm son ekinin çıkarılması görüldü. |
| `git grep -n DxgiX86SharedFence <E5> -- …` | 0 | E5 menü erişimleri ve E4'ten miras satırlar bulundu. |
| `git grep -n -E 'DxgiX86SharedFence\|DX11-32 fence\|SharedFence' <base> -- …` | 1 | İncelenen sekiz üretim dosyasında eşleşme yok. |
| `rg -n -C 1`, `git ls-tree`, `git diff --exit-code HEAD -- …` | 0 | Mevcut satır konumları ve bloblar kaydedildi. İncelenen sekiz üretim dosyasında yerel fark yok. |

Tarihsel E5 `tools/dx9-x86/host.cpp:492` çağrısı `lifecycle->softDeadline`, `:531` çağrısı `frame.textCount` için `std::min` referansı bağlıyor. Aynı dosyanın `std::min/max/clamp` taramasında iki `min` eşleşmesi var. Alanlar `tools/dx9-x86/dx9_wire.h:96–191` packed bölgesinde, sırasıyla `:183` ve `:137`. Bunlar salt kaynak bulguları. E5 `tools/dx9-x86/proxy_dxgi.cpp:1186` varsayılan olarak `Setting(L"SharedFence", false)` okuyor. A4 menü kapalı varsayılanının çalışma zamanı doğrulaması yapılmadı.

## Test durumu ve öz denetim

- RED 0, GREEN 0, kapalı eşitlik 0. Özgün E5 paketinin 11 maddesinden 0 çalıştırıldı. CPU kabul grubu 0, derleme 0, ASan 0, UBSan 0. Tarihsel E5 kanıtı yeni test sonucu olarak sayılmadı.
- Tarihsel `tests/test_game_fence115.py:21–25,160` incelendi. Paket bridge ve host gövdelerini kullanıyor ve `-fsanitize=address,undefined` ile derlenmek üzere tanımlı. Menü ile `Config` bu paketin girişleri arasında yer almıyor. A4 için fixture, platform sahtelemesi veya test sınırı eklenmedi.
- `tests/test_measure_experimental115.py:79–88` kaynak denetimi, mevcut temizlik durumunu ve alan gerekli olduğundaki denetimi ayrı kod yollarında tutuyor. Her iki yol da bu işlemde yalnız okundu.
- Durdurma nedeni E5 ile eklenecek yeni `WaitGameFence` yardımcısının tabanda bulunmaması değil, E5 menüsünün önceden var saydığı ve E5 farkının getirmediği sınıf üyesi. Kısmi uygulama, kaynak uyarlaması, cherry-pick, commit veya push yapılmadı. Alınan upstream kodu yok.
- Windows, fiziksel GPU ve oyun testi yapılmadı.
