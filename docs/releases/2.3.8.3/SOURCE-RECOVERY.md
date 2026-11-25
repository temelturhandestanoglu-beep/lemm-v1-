# 2.3.8.3 kaynak ve paket kimliği

Taban ürün commit'i `0971c53f3e23ab6bd5cbc286b2601902d38264e5`, Git
ağacı `85141beb8b68be2196012ba139981cfb7a2fab01` ve kanonik kaynak
SHA-256 değeri `df3a0a76af112d11c171c9c685e52bbfd2343754235e6678981e7496bcd0c496`.

2.3.8.3'ün kesin kaynak kimliği `SOURCE_REVISION.txt`, `BUILD-INFO.json`
ve `evidence/2.3.8.3/source-manifest.json` içindedir. Native dosyalar,
kurucu ve otomatik testler aynı temiz kaynak commit'ine bağlı olmalıdır.
Yeni tarif `packaging/v2383` dizinindedir.

Kaynak, özel `temelturhandestanoglu-beep/lemm-v1-` deposuna ayrı
kurtarma kaydıyla taşınır. Ürün commit'i ile bu kaydı taşıyan commit ayrı
kimliklerdir. 2.3.8.2 tabanı mevcut
`29ee8821483b6e8553e17c11ecb14e7f021746cd` kurtarma zincirinde korunur;
yeni delta bu tam tabanın üzerine uygulanır. Yeni kurtarma commit'i ve
bundle SHA-256 değeri teslim raporunda belirtilir. Kaynak kurtarma
doğrulaması gerçek GPU/oyun kabulü değildir.

Yükseltme girdisi 2.3.8.2 NR Dahil paketidir: ZIP SHA-256
`c2616bbd884b2722a930fd3d91218c2529c6cb777ecdfb1d5178c88dc8cdb016`,
517.590.044 bayt. Açılmış paketin kaynak/manifest/kritik dosya/envanter
mühürleri `recipe.py` içinde sabittir. 2.3.1 yalnız montaj tabanıdır;
yükseltme ve geri alma 2.3.8.2 girdisiyle sınanır.

Model ve lisans dosyaları doğrulanmış önceki paketten baytları değişmeden
alınır. Eski ZIP'ler, mühürlü manifestler ve eski kaynak tarifleri yeni
sürüm diye değiştirilmez.
