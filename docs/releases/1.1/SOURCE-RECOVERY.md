# Lemmylevni 1.1 Base R5 — kaynak kurtarma

Bu belge bu paketin kaynak kimliğini açıklayan güncel belgedir. 1.04 rc2, korunacak sağlayıcı dosyalarının başlangıç paketidir; R5'in kaynak sürümü değildir.

## R5 temel zinciri

R5, tam R4 `257ba6b7946b1d23c61d966cf9cc860a74802e07` commit'i üzerine kurulur. R4'ün sabit kaynak checkpoint'i:

https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/735ded6ccc24fc00bcde749445bfc9de10f4f642/development/mochi-1.1/r4-hotfix-source

Bu temel geri kurulduktan sonra güncel R5 teslim kaydının belirttiği artımlı Git bundle'ı SHA-256 ile doğrulanıp uygulanır. Kesin R5 commit'i paketin `SOURCE_REVISION.txt` ve `evidence/1.1/source-manifest.json` dosyalarındadır. Teslimdeki R5 kurtarma manifesti bundle'ın bu temele bağlı olduğunu ve son ağaç kimliğini belirtir. R4 veya daha eski test fişleri R5 testleri olarak kullanılmaz.

Aşağıdaki R3→R4 zinciri tarihsel temel kurtarmasıdır.

## Kesin kimlik

- Ürün commit'i: paketin kökündeki `SOURCE_REVISION.txt`.
- Git ağacı, dosya SHA-256 kimlikleri ve bütün kaynak manifesti: `evidence/1.1/source-manifest.json`.
- Derlenen ana DLL, NR ve native Mochi kimlikleri: `evidence/1.1/core-build.json`, `nr-build.json`, `native-build.json`.
- Resmî Mochi etiketi: `v0.1.0`; commit `a0b75c37f9cb78d59fee830301607f1a5f72c875`.
- Seçilen resmî hotfix düzeltmeleri: `v0.1.0-hotfix`, commit `c538883e79d0b13601f7ddd0d5e6e231bb619aa9`; kapsam ve dosya kimlikleri `evidence/1.1/mochi110-hotfix.json` içindedir.

## Yeniden kurma zinciri

R4, doğrulanmış R3 commit'i `b0d0fde51ccbe7d0bfa90487f0103cf7288f4849` üzerine kuruludur. R3'ün eksiksiz geri kurma tarifi ve bölünmüş betik manifesti şu sabit GitHub commit'inde bulunur:

[R3 kaynak geri kurma kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/102c757d5acfffc58c4d289bf68b0117d24a4346/development/audit-r3-20261128/recovery)

R4 teslim kaydı, bu temelin üzerine uygulanacak R4 Git bundle'ını, SHA-256 değerini ve son commit'i gösterir. Önce R3 geri kurma betiğinin sabitlediği arşivler doğrulanır; ardından R4 bundle'ı doğrulanıp tam R4 ürün commit'i seçilir. Bu aşamadaki ağaç R4 checkpoint'inin kaynak manifestiyle eşleşmelidir. Sonraki R5 bundle'ı uygulandıktan sonra bu R5 paketinin `source-manifest.json` dosyasıyla karşılaştırılır. Oturuma özgü `/tmp` veya çalışma klasörü, kalıcı kaynak adresi olarak kullanılmaz.

İlk R4 kaynak adayı `2db4dac248ff9604afdd8bc24ffa7d69fbff904f`, kullanıcı resmî hotfix'in yararlı düzeltmelerini istemeden önce sabitlenmiştir. Bu ara adayın yayımlanmış kurtarma kaydı ve testleri tarihçedir; final paketin `SOURCE_REVISION.txt` kimliği yerine kullanılamaz. Güncel teslim kaydındaki son bundle ve manifest esas alınır.

Yalnız R4 değişikliklerini içeren bir bundle, tek başına eksiksiz kaynak değildir; R3 temeli de gerekir. Önceki R2/R3 test raporları son commit'in yeni testleri yerine geçmez. Yeniden üretimde kullanılan derleyiciler, SDK, shader araçları ve resmî model girdileri kendi SHA-256 kayıtlarıyla doğrulanır.

## Doğrulamanın sınırı

Kaynak kurtarma, derleme ve CPU/kurucu testleri gerçek Windows sürücüsü, fiziksel GPU veya oyun kabulü değildir. Bu sonuçlar ayrı kalır. Kaynak kimliği eşleşse bile farklı bir derleyici veya SDK ile çıkan DLL'in aynı baytları üretmesi ayrıca doğrulanmalıdır.
