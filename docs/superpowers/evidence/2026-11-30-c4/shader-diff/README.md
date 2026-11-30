# C4 — Tiles / Reduce DXIL karşılaştırması

30 Kasım 2026. Sabit araç: `/workspace/lemmylevni-tools/windows-cross/dxc/bin/dxc`.
Her iki taban shader ve yeni shader için `dxc -dumpbin <dosya.cso>` çalıştırıldı; **4/4 komut exit 0**.
Tam komutlar, kaynak CSO kimlikleri ve disassembly kimlikleri `dumpbin-records.json` içindedir.

## Sonuç

**Tiles ve Reduce içindeki bütün yürütülebilir LLVM fonksiyon tanımları aynıdır.**
Fonksiyonlar içindeki etiketler, dallar, sabitler, çağrılar ve metadata referansları dahil
disassembly metni hiçbir normalizasyon uygulanmadan bayt düzeyinde karşılaştırıldı.
Intrinsic deklarasyonları da aynıdır.

| Aşama | CSO taban → yeni | Fonksiyon | LLVM komut satırı | Fonksiyon gövdesi SHA-256 (iki sürümde aynı) |
|---|---:|---:|---:|---|
| Tiles | 8244 → 8244 bayt | 1 | 986 | `68d461a6ccf4481da9181eaad417fb6a3208e729cffa244f3832d720f3dd299f` |
| Reduce | 62500 → 62504 bayt | 1 | 9054 | `2456ed17e778028ea2f2d4dfdbdcd42aa0edff22945f905837b7a1324fe5bd44` |

Her tam disassembly'de yalnız dört satır farklıdır:

1. Shader kimlik hash'i.
2. Cbuffer yansıması: `[32 x i8]` → `[36 x i8]`.
3. `%Parameters` LLVM tipi: önceki sekiz alanın sonuna bir `float` eklenir.
4. Cbuffer kaynak metadatasındaki boyut: `i32 32` → `i32 36`.

Bu dört sınıf normalleştirildiğinde **tam disassembly'ler de aynıdır**.
Karşılaştırma yalnız bu gözlenen dört değişiklik sınıfını kabul etmiştir; diğer satırlar korunmuştur.
Tam farklar `tiles.diff` ve `reduce.diff` dosyalarındadır.

## İkili container

DXBC container parçaları da ayrı SHA-256 değerleriyle karşılaştırıldı:

- `SFI0`, `ISG1`, `OSG1`, `PSV0`: iki aşamada da bayt düzeyinde aynı.
- `HASH`: shader kimliği değişti.
- `DXIL`: cbuffer tip/boyut metadatası değişti.
- Tiles DXIL parçası: 7896 → 7896 bayt.
- Reduce DXIL parçası: 62176 → 62180 bayt; toplam CSO'daki 4 bayt artışın tamamı bu parçadadır.

Dolayısıyla Reduce'un 4 bayt artışı yeni bir LLVM komutuna karşılık gelmez. Görülen fark,
cbuffer tip/boyut metadatasının kodlanması ve buna bağlı shader/container kimlikleridir.

## Kanıt dosyaları

- `analysis.json`: karşılaştırma sonucu, fonksiyon hash'leri, komut/deklarasyon sayıları ve container parça kimlikleri.
- `dumpbin-records.json`: dört gerçek DXC komutunun sonucu ve bütün CSO/disassembly kimlikleri.
- `tiles-baseline.ll`, `tiles-current.ll`, `reduce-baseline.ll`, `reduce-current.ll`: tam DXC disassembly çıktıları.
- `*-executable.ll`: değişmeden karşılaştırılan yürütülebilir fonksiyon tanımları.
- `tiles.diff`, `reduce.diff`: tam disassembly farkları.

Bu kanıt DXIL düzeyindedir. Windows sürücüsünün nihai GPU makine kodu veya fiziksel GPU/oyun çalıştırması incelenmedi.
