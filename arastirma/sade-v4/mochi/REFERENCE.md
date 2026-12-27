# Kaynak ve kapsam

[Referans dalındaki sabit kayıt](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/a6137128610d755a4e1cf4bc10827eaf0eaf1ce1/arastirma/claude-ogrenilmis-gecis) yalnız okundu. [Kayıt listesi](reference/manifest.json) dokuz Git nesnesinin içerik özetini içerir. Altı Python ve JSON dosyası aynı baytlarla burada saklandı. Üç açıklama belge olarak kaynakta kalır.

* [Gerçek ağ](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a6137128610d755a4e1cf4bc10827eaf0eaf1ce1/arastirma/claude-ogrenilmis-gecis/gercek-ag/README.md) Wave32, tek mip seviyesi, aygıt özellikleri ve yalıtılmış sürücüyü tanımlar. Oradaki RX 9070 XT benzerliği bu çalışmanın sonucu değildir.
* İz ölçümü her yöntem için aynı yöntemin olaysız ikizini çıkarır. Yeni açılan bölgeyi, mesafesi eşlenen görünür kontrolü ve açılmadan beri geçen süreyi ayırır. Özgün betiklerdeki yerel dosya yolları burada geçerli değildir. Eski ölçümlerin yeni adaylara taşınması uygun olmaz.
* [Sınav](SCENES.md) için iki başlangıç değerinde altı giriş dizisi yeniden üretildi. Arşivdeki görüntü ve hareket özetleri ayrı ayrı karşılaştırıldı. Bu, model çıktılarının doğrulaması değildir.
* [Patlama incelemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a6137128610d755a4e1cf4bc10827eaf0eaf1ce1/arastirma/2.1.19/patlama/SONUC.md) efekt sırasında ağ müdahalesiyle efekt bittikten sonra aynı girdide kalan geçmiş farkını ayırıyor. Silver yazılım deneyi, XeFG veya fiziksel donanım kanıtı sağlamıyor.

## Girdiler

[Ağırlıkların hazırlanması](ASSETS.md), [özgün test programı ve shader çiftleri](BUILD.md), [özel araç zinciri](DEPS.md) ve [altı sahnenin kimliği](evidence/inputs40.json) birbirinden bağımsız denetlenir. Araştırma dizinine ağırlıklar, üçüncü taraf sürücü ikilileri, görüntü veya hazır çalıştırılabilir dosya konmaz. Bütün ölçümler 3,00 düzeyinden başlar.
