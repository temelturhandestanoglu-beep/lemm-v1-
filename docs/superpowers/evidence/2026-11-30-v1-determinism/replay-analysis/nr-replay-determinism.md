# V1: NR-TEKRAR.exe determinism incelemesi

## Sonuç

Teslim edilen 1.1.3 ve 1.1.4 NR-TEKRAR ikilileri arasında C1/C4 kaynak kodu değişikliği saptanmadı. Korunan derleme nesnelerinde 429 `.text` bölümünün tamamı ve tüm COFF relokasyon kayıtları byte-identical. Değişen tek COFF veri bölümü, JSON assertion içine gömülen mutlak `__FILE__` yoludur. Sürüm kaynağında ayrıca beklenen 1.1.3 → 1.1.4 farkı vardır.

Bu iki girdinin son PE yerleşimine etkisi hash farkını açıklar. Son EXE disassembly karşılaştırmasında 103.969 instruction satırından farklı olan 760 satırın tamamı yalnız RIP-relative veri adresi farkıdır; instruction adresleri, mnemonic ve diğer operandlar değişmemiştir. Bu çıkarım yeni derleme çalıştırılmadan, korunan gerçek girdiler üzerinden yapılmıştır.

## Doğru paket ve derleme kimliği

| Alan | 1.1.3 | 1.1.4 |
|---|---|---|
| SHA-256 | `53089d2f2c6877b3c8a38fb260ec8989e7aff64357b14b1ca6ac87a4458cde3f` | `717a7f60c51bc0540f62c7dce3f1bfb31541b1cc621ae17a3698c2e1c389f270` |
| EXE boyutu | 537.600 bayt | 537.600 bayt |
| Kaynak revizyonu | `89d2bd934c325ad486161dc25aedabfd2e3c32d0` | `e5013a88ee12281b31d363ab5cf0125ae170d9ec` |
| Derleme dizini | `/workspace/library-files/lemmylevni-1.1.3-final2-validation-20261130/native/nr-replay` | `/workspace/library-files/lemmylevni-1.1.4-20261130/final-native/nr-replay` |
| replay.obj SHA-256 | `5549b2ded5f0da46496367d438fbd64813bfa8fe2bf3013a6dee3fd6fff43d95` | `2720e09653149975e145841d580543d3d36f583f19f5b16c1389e44fa98e553a` |

Her sürümde `Olcum-Araclari/NR-TEKRAR.exe` ve `Teshis/NR-Tekrar/NR-TEKRAR.exe`, bu tablodaki ilgili derleme EXE'siyle byte-identical bulundu. Paket kökleri `/workspace/library-files/lemmylevni-1.1.4-20261130/base113` ve `/workspace/library-files/lemmylevni-1.1.4-20261130/package`.

Dikkat: `/workspace/library-files/lemmylevni-1.1.3-final-validation-20261130/native/nr-replay` ara derlemedir; EXE hash'i `be8a00773c78a794336079dfe993c51233baee82d7b3bfec27555948fc8a30bc` olduğundan teslim edilen base113 paketi için doğru eş değildir. Teslim edilen 1.1.3 kökü **final2-validation**'dır.

## Kaynak ve komut kanıtı

`build-result.json` manifestlerindeki 11 girdinin 10'u aynıdır. Tek fark `OptiScaler/resource.h` içindeki `VER_FORK_VERSION`, `VER_FORK_RELEASE_BUILD` ve `VER_FORK_FILE_VERSION` satırlarının 1.1.3'ten 1.1.4'e değişmesidir. Korunan source kopyaları ve bildirilen Git revizyonları bağımsız SHA-256 ile eşleştirildi. 1.1.4 girdileri güncel çalışma ağacı ve orijinal kaynak ağacıyla da eşleşir.

`tools/build-nr-replay-cross.py:32-47`, ana CPP'nin tırnaklı include zincirini izler ve PE sürüm girdilerini ekler. Bu kapanışta `OptiScaler/Config.h` ve `OptiScaler/dlssnr/amd/PresentExperimental.h` yoktur. Böylece bu iki dosyaya yapılan C1/C4 değişikliklerinin burada dolaylı derlenme varsayımı desteklenmez.

Tarif SHA-256 her ikisinde `48817a0e76448e5f0c07c887a0544933772034e5d7c3f0b2cba78fab318ba946`. Kayıtlı clang, lld-link ve llvm-rc hash'leri aynıdır. Üç derleme komutu, yalnız çıktı kökü yer tutucuya dönüştürüldüğünde tam eşleşir; tam argüman dizileri eşlik eden JSON'dadır.

`tools/build-nr-replay-cross.py:99-108`, kaynakları `out/source` altına kopyalar ve CPP'yi bu mutlak yoldan derler. Komut `/O2` içerir; `NDEBUG` tanımı ve kaynak yolu normalleştirme bayrağı içermez. `external/nlohmann/json.hpp:2569-2571` içindeki `JSON_ASSERT(x)` → `assert(x)` eşlemesi, sabit SDK'nın `assert.h:20-35` tanımıyla `_wassert(..., _CRT_WIDE(__FILE__), __LINE__)` çağrısına açılır. Nesnede `_wassert` için 500 ve yol sabiti için 546 relokasyon vardır; assertion kodu gerçekten üretilmiştir.

## Tek değişen COFF bölümü

Her `replay.obj` dosyası 1.875 bölüm, 6.135 sembol kaydı (aux hariç 4.259 sembol) içerir. Veri ve relokasyon karşılaştırmasında 1.874 bölüm aynı, yalnız bölüm #588 `.rdata` farklıdır:

```text
1.1.3 — 258 bayt, UTF-16LE ve son NUL dahil:
/workspace/library-files/lemmylevni-1.1.3-final2-validation-20261130/native/nr-replay/source/tools/../external/nlohmann/json.hpp

1.1.4 — 234 bayt, UTF-16LE ve son NUL dahil:
/workspace/library-files/lemmylevni-1.1.4-20261130/final-native/nr-replay/source/tools/../external/nlohmann/json.hpp
```

Bu yol her iki EXE'de dosya ofseti `0x6a80c`, RVA `0x6b60c` konumundadır. COFF sembol farkları yalnız aynı bölümün boyut/checksum aux kaydı ile aynı yol sabitinin içerikten türetilen sembol adıdır. Ham kod değişmediği halde yol 24 bayt kısalınca, son `.rdata` sanal boyutu hizalama nedeniyle 129.620 → 129.604 olur; bunun arkasındaki veri ve import adresleri kayar.

## PE düzeyindeki gözlem

| Bölüm | Ham bayt eşitliği |
|---|---|
| `.text` | Farklı; değişen 760 instruction satırının tamamı yalnız RIP-relative veri adresi |
| `.rdata` | Farklı; yol, yerleşim ve adres kayıtları |
| `.data` | Aynı |
| `.pdata` | Farklı; veri yerleşimiyle ilişkili adres kayıtları |
| `.gfids` | Aynı |
| `_RDATA` | Aynı |
| `.rsrc` | Farklı; sürüm kaynağı |
| `.reloc` | Farklı; veri yerleşimiyle ilişkili adres kayıtları |

Korunan `.res` dosyaları 728 bayttır; yalnız dört bayt değişir: `0x76` ve `0x7e` konumlarında 3 → 4; `0x1b0` ve `0x290` konumlarında ASCII 3 → 4. Bu, dosya/ürün sürümünün sayısal ve metinsel karşılıklarıdır.

Link komutu `/Brepro` içerir. İki PE'de debug türü `Repro (0x10)` bulunur; PE timestamp alanları `0xeb7d261` ve `0xda260f27` olarak farklıdır. Bunlar gerçek derleme tarihi olarak yorumlanmamalıdır. Korunan COFF `.obj` timestamp değerleri ise 2026-11-30T03:53:45+00:00 ve 2026-11-30T10:58:44+00:00; nesne hash'inin ayrıca zamana bağlı olduğu doğrudan görülür. Bu COFF zaman farkının final `/Brepro` EXE'ye etkisi bu incelemede ayrı olarak izole edilmedi.

## Sınırlar ve V1 için anlamı

Bu bulgular NR-TEKRAR EXE farkını C1/C4 işlev değişikliğine bağlamayı reddeder. Farkın somut bileşenleri assertion kaynak yolu, yolun yerleşim etkileri ve sürüm kaynağıdır. Farklı çıktı klasörlerinde aynı kaynakla byte-identical üretim hedefleniyorsa assertion metnindeki mutlak kök sabitlenmelidir. Assertion'ları `NDEBUG` ile kaldırmak ayrı bir davranış değişikliği olur; mevcut doğrulamalar korunmalıdır.

NR-TEKRAR komut satırından verilen runtime DLL'yi `LoadLibraryExW` ile yükler (`tools/nr-replay-136.cpp:59`); EXE kodunun aynı olması, dış runtime DLL'nin veya GPU sonucunun aynı olduğu anlamına gelmez. Burada yeni derleme, Windows/GPU çalıştırması, kaynak/tarif değişikliği veya Git yazımı yapılmadı. İlerideki tüm derlemeler için genel determinism garantisi verilmedi.

## Yeniden incelenebilir kanıt

Makinece okunabilir tam sonuç: `/var/tmp/lemmylevni-115-work/v1/replay-analysis/nr-replay-determinism.json`. Kaynak SHA-256 tablosu, tam compile/resource/link komutları, tüm PE bölüm hash'leri ve fark sayıları burada bulunur.

Kullanılan ikili inceleme komutları:

```sh
source /workspace/lemmylevni-tools/build-env.sh
llvm-objdump -d --no-show-raw-insn /workspace/library-files/lemmylevni-1.1.3-final2-validation-20261130/native/nr-replay/NR-TEKRAR.exe
llvm-objdump -d --no-show-raw-insn /workspace/library-files/lemmylevni-1.1.4-20261130/final-native/nr-replay/NR-TEKRAR.exe
llvm-readobj --file-headers --coff-debug-directory /workspace/library-files/lemmylevni-1.1.3-final2-validation-20261130/native/nr-replay/NR-TEKRAR.exe /workspace/library-files/lemmylevni-1.1.4-20261130/final-native/nr-replay/NR-TEKRAR.exe
```

COFF çözümlemesi Python `struct` ile, başlık `<HHIIIHH`, bölüm `<8sIIIIIIHHI`, sembol `<8sIhHBB`, relokasyon `<IIH` kullanılarak bellekte yapıldı. Bölümler sıraları korunarak karşılaştırıldı; her `.text` payload ve her relokasyon kaydı birebir karşılaştırıldı. Disassembly normalizasyonu yalnız `#` sonrası mutlak adres yorumunu ve `-?0x[0-9a-f]+(%rip)` ifadesini kaldırdı; instruction adresi, opcode adı ve diğer operandlar korunarak karşılaştırıldı.
