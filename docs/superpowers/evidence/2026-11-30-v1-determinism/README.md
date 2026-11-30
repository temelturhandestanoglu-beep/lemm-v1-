# V1 — 1.1.3 / 1.1.4 belirlenimlilik incelemesi

**Sonuç: fark nedenleri açıklandı. Eski damgayla tek temiz native derleme başarılı; PE başlığı ve sürüm kaynağı dışındaki tam ikili eşitliği sağlanmadı.** Kalan farkın nedeni mutlak derleme yollarına bağlı MSVC RTTI adları ve bunların bağlantı adreslerine etkisidir. Bu sonuç eşitlik testi geçti diye kaydedilmedi.

## Sabit girdiler

- 1.1.3 kaynak: `89d2bd934c325ad486161dc25aedabfd2e3c32d0`.
- 1.1.4 kaynak: `e5013a88ee12281b31d363ab5cf0125ae170d9ec`.
- İki tam ZIP yeniden SHA-256 doğrulamasından geçirildi; incelenen mevcut dosyalar ZIP üyeleriyle bayt bayt eşleşti.
- `third_party/mochizuki`, `OptiScaler/dlssnr/backend`, replay CPP ve üç derleme tarifi Git karşılaştırmasında değişmemiştir.
- İnceleme, üretim dosyalarını ve tarifleri değiştirmedi.

## Tarifler ve kaynak kapsamı

| İkili | Tarif | Derlenen kapsam |
|---|---|---|
| MochizukiNative.dll | `tools/build-mochizuki-native-cross.py` | 42 üretim TU; 3 loader/thunk yardımcı derlemesi ve 1 probe ile 46 çağrı |
| MochizukiNrRuntime.dll | `packaging/h025/rebuild/build-mochizuki-cross.py` | 7 TU |
| NR-TEKRAR.exe | `tools/build-nr-replay-cross.py` | `tools/nr-replay-136.cpp`, 1 TU |

Bütün gerçek eski/yeni compile/resource/link argv kayıtları ve kaynak yolları `source-recipes.json` içindedir. Native için 215, NR runtime için 107 proje dosyalı muhafazakâr literal include kapanışı çıkarıldı. Replay tarifinin kendi transitif kaynak listesi 11 girdidir. Üçünde de `OptiScaler/Config.h` ve `OptiScaler/dlssnr/amd/PresentExperimental.h` bulunmadı. Dolayısıyla bu üç ikilinin farkını C1/C4 davranış kodunun derlenmesine bağlayan varsayım desteklenmiyor.

Include çözümlemesi koşulları çalıştırmadan, gerçek `/I` ve `/FI` yollarını izler. Çözülemeyen optional/generated include adları JSON içinde açıktır; SDK sistem başlıkları proje kapanışı sayısına katılmamıştır.

## PE bölüm sonuçları

Her dosya için sabit LLVM 20.1.2 ile `llvm-readobj --sections --file-headers` gerçekten çalıştırıldı. Hashler, bölümün `SizeOfRawData` baytlarını ve disk hizalama dolgusunu kapsar. `min(VirtualSize, SizeOfRawData)` ile sınırlandırılan içerik hashleri de ayrıca kaydedildi. Tam SHA-256 değerleri `result.json` ve `section-comparison.json` içindedir.

| İkili | Değişen bölümler | Aynı bölümler |
|---|---|---|
| MochizukiNative.dll | `.text`, `.rdata`, `.data`, `.rsrc`, `.reloc` | `.pdata`, `.gfids`, `.tls`, `_RDATA` |
| MochizukiNrRuntime.dll | `.text`, `.rdata`, `.data`, `.rsrc`, `.reloc` | `.pdata`, `.gfids`, `.tls`, `_RDATA` |
| NR-TEKRAR.exe | `.text`, `.rdata`, `.pdata`, `.rsrc`, `.reloc` | `.data`, `.gfids`, `_RDATA` |

Fark sayımları bu raporda bitişik farklı bayt aralıklarıdır; iş emrindeki başka bir diff aracının “küme” sayılarıyla aynı ölçü değildir.

## Mochizuki: damga ve kaynak yolunun ayrı etkileri

`NR_BUILD_STAMP`, `nr_pipeline_binary.hpp:470–478` içindeki pipeline-cache kimliğine katılır. Üretim `pal::hash` işleviyle yeniden hesaplanan değerler, eski/yeni nesnelerdeki değişen `mov rdx, imm64` sabitlerine birebir eşleşti:

| Rol | Eski sabit | Yeni sabit |
|---|---|---|
| native | `0x41218c4c56cefc49` | `0x10c8ed3bc745b5e1` |
| nr | `0x4b1ef5680f0018e3` | `0xd9729e4e4da2a3ea` |

Native için `nr_runtime` ve `nr_frame_reuse`; runtime için `nr_runtime` ve `MochizukiNrRuntime` nesnelerindeki ilgili 1514 baytlık kod bölümünde yalnız bu 8 bayt değişti. Ayrıntı `stamp-instruction-differences.json` içindedir. Native içindeki görünür build-string de 1.1.3 → 1.1.4 ve commit ile değişir.

İkinci neden clang 20.1.2 MSVC isim üretimidir: anonim namespace adındaki `?A0x...@` parçası, komut satırındaki ana kaynak yolunun XXH3 özetinin alt 32 bitidir. [Sabit LLVM 20.1.2 kaynak kodu](https://github.com/llvm/llvm-project/blob/llvmorg-20.1.2/clang/lib/AST/MicrosoftMangle.cpp) bu mekanizmayı tanımlar; blob `42b735ccf4a2ce4fbd2e17b4a2c5ebc1c4db1d20` incelendi.

Örnek `nr_runtime.cpp`:

- Eski kök `/workspace/scratch/c18ac65890af/lemmylevni-1.1.3`: `16C8348E`.
- Yeni kök `/workspace/scratch/a61e04918716/src`: `93B49ED3`.

Bu değerler hem gerçek compile argv yollarından hesaplandı hem nesnelerin RTTI adlarında bulundu. `nr_pe_menu` için `5ED3B9F9` → `E4D4BD7` değişimi metin uzunluğunu da değiştirir. RTTI veri yerleşimi ve bağlı veri adresleri kaydığı için nihai PE `.text`, `.rdata` ve relokasyon baytları, üretim işlem kodunda yeni bir davranış eklenmeden değişebilir. Native için 33, runtime için 7 kaynak yolunda hash/ad eşleşmesi kaydedilmiştir.

## İstenen eski damgalı temiz native yeniden derlemesi

Tarifin kendisinde bir `--stamp` seçeneği yoktur. `NR_BUILD_STAMP` ortam değişkeni de okunmaz. Tarif ve kaynak kimliğini değiştirmeden, clang MSVC sürücüsünün normal `CL` seçenek mekanizması kullanıldı. Ön `-###` kontrolünde son efektif cc1 seçeneklerinin eski tanımı kaldırıp istenen literal değeri koyduğu doğrulandı.

1.1.3 DLL içinde okunan tam eski literal:

```text
0.1.0-lemmylevni-1.1.3-89d2bd934c32
```

Gerçek çağrı:

```sh
source /workspace/lemmylevni-tools/build-env.sh
CL='/clang:-UNR_BUILD_STAMP /clang:-DNR_BUILD_STAMP=\"0.1.0-lemmylevni-1.1.3-89d2bd934c32\"' \
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3 -B /home/agent/lemmylevni-115-work/source114/tools/build-mochizuki-native-cross.py --repo /home/agent/lemmylevni-115-work/source114 --tools-root /workspace/lemmylevni-tools --out /var/tmp/lemmylevni-115-work/v1/native-oldstamp --clean --jobs 2 --glslang /workspace/lemmylevni-tools/glslang-16.5.0/bin/glslang
```

- Tek temiz koşu; çıkış 0; **185.004 saniye**; 46/46 başarılı clang çağrısı.
- Kaynak kimliği build öncesi/sonrası `e5013a88…`; `source_matches_revision`, kaynak manifesti ve tarif hashleri korundu. Sahte `89d2bd93…` source_revision kullanılmadı.
- Yeni boş çıktı dizini kullanıldı; önceki nesneler alınmadı.
- DLL SHA-256: `011c06f82d0ddfdab6fc848fe58d48bc11ba6e29f69bc1876c9d148d9f1f00f2`.
- Eski paketle eşleşen 1.1.3 nesnelerine göre bütün `.text` ve `.rdata` payloadları eşittir. 46 nesnenin 34’ünün bütün bölüm veri/relokasyon kayıtları eşittir; kalan 12 nesnede yalnız `.data` RTTI adları değişir.
- Nihai DLL için PE/resource dışı eşitlik **false**: farklı mutlak kaynak kökü RTTI yol hashlerini değiştirmeye devam eder. Yalnız damgayı geri almak bu tarifi yoldan bağımsız yapmaz.

Bu çıktı yalnız V1 teşhis derlemesidir; 1.1.5 ürün paketine konmaz. Ham tarif argv ile `CL` ortamı birlikte `oldstamp-invocation.json` içinde saklanır; `build-result.json` tek başına bu özel deneyi anlatan yayın kanıtı sayılmaz.

## NR-TEKRAR

1.1.3 için paketle gerçekten eşleşen kök `lemmylevni-1.1.3-final2-validation-20261130/native/nr-replay` dizinidir. İlk `final-validation` dizini ara derlemedir ve karşılaştırma tabanı olarak kullanılmadı.

- Replay CPP, JSON başlığı, proje başlıkları ve tarif aynı; 11 girdiden yalnız `resource.h` sürüm etiketleri değişir.
- 1875 COFF bölümünden yalnız #588 `.rdata` farklı: JSON assertion içindeki UTF-16LE `__FILE__` yolu 258 → 234 bayt.
- 429 `.text` bölümünün tümü ve COFF relokasyon kayıtları aynı.
- Son EXE’lerin 103969 instruction satırında farklı 760 satırın tamamı RIP-relative veri adresi değişikliğidir; instruction düzeni veya opcode/diğer operand farkı yoktur.
- `.res` içinde yalnız dört sürüm baytı değişir.
- `Olcum-Araclari` ve `Teshis/NR-Tekrar` kopyaları her sürümde birbirine ve ilgili retained build çıktısına eşittir.

Tarif `/O2` kullanır, `NDEBUG` tanımlamaz. `JSON_ASSERT` → `assert` → `_wassert(..., __FILE__, ...)` yolundaki mutlak dosya adı gerçekten üretilir; nesnede 500 `_wassert` relokasyonu vardır. Bağlantı `/Brepro` kullanır. Nesne zaman damgalarının farklı olduğu görüldü; bunların son `/Brepro` PE üzerindeki etkisi ayrı bir yeniden derlemeyle izole edilmedi. Ayrıntılı kanıt `replay-analysis/nr-replay-determinism.json` ve aynı adlı Markdown dosyasındadır.

## Sınırlar ve entegrasyon

- Windows, fiziksel GPU ve oyun çalıştırılmadı.
- Beklenen dosya eşitliği sağlanmış gibi sunulmadı; farkın kaynak yolu ve damga nedenleri kaydedildi.
- Yeni tarif, yeni runtime özelliği veya determinism düzeltmesi uygulanmadı.
- Git’e yalnız `evidence-files.json` içindeki küçük dosyalar alınır. `native-oldstamp` altındaki DLL/EXE/OBJ ve büyük kaynak manifestleri bu listeye dahil değildir.
