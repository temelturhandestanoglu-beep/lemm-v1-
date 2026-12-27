# 21. seri için ayırıcı deney · Yeniden görünen yüzey ve aydınlanma

Sade’de bir katkının güvenini, diğer katkıdan ne kadar farklı olduğundan ayrı değerlendirmek gerekiyor. Yeni görünür olan yüzeyde ikinci katkı eksik olabilir. Aynı fark, yüzey sabitken ışığın açılması veya farklı iki geçişin farklı renk üretmesi yüzünden de oluşur.

## Gözleme dayanan başlangıç

[20. seri işaret deneyi](evidence/crownage.json) merkezleri, iki katkıyı ve önceki katkıyı aynı tutuyor. Bu testte yeni yüzey işaretinin kendi etkisi çok büyük. [İşaretlerin dağılımı](FRESHTRACE.md) gerçek ölçüm düzeninde geçmişin yeniden kabul edildiği kareleri gösteriyor. Bu ikisi bir arada kontrolün yanlış zamanda sürme olasılığını gösterir. Yanlış zamanlama tek başına bütün hataları açıklamayabilir.

- Marrs ve arkadaşlarının NVIDIA’daki [Adaptive Temporal Antialiasing](https://research.nvidia.com/publication/2018-08_adaptive-temporal-antialiasing) araştırmasında, [yöntemin sınıflandırma bölümünde](https://research.nvidia.com/sites/default/files/pubs/2018-08_Adaptive-Temporal-Antialiasing/adaptive-temporal-antialiasing-preprint.pdf#page=3) görünürlük değişimi hareket vektörleri üzerinden önce değerlendiriliyor. Önceki sınıfın kısa süre korunması geçiş titremesini azaltıyor. Hareket vektöründeki belirgin değişim bu geçmişi sıfırlayabiliyor. Yöntem gerektiğinde ek örnek alabiliyor. Bizim deneyimiz mevcut iki katkıyla sınırlı. Bu makale NVIDIA’nın oyun referansındaki kapalı modelin iç yapısını belgelemiyor.
- Lasse Jon Fuglsang Pedersen’in Playdead için yazdığı açık kaynak [TemporalReprojection.shader](https://github.com/playdeadgames/temporal/blob/4795aa0007d464371abe60b7b28a1cf893a4e349/Assets/Shaders/TemporalReprojection.shader#L298-L319) geçmiş sınırlandırmasını ve parlaklık üzerinden geri besleme ağırlığını ayırıyor. Parlaklık farkı iki parlaklığın büyüğü ve bir taban değerle normalize ediliyor. Bu sayede karanlıkta küçük mutlak farkların bölme yüzünden büyümesi önleniyor. İki farklı rengin parlaklığı aynı olabileceği için bu yaklaşımı tek başına renk doğrulaması sayamayız. Sade’ye mahalle rengi eklemiyoruz.

## Hipotez ve ölçüm

[İki ek müdahalede](freshgate.py) aynı Cedar kaynağı kullanılacak. `unused` yalnız geçmiş çevresiyle birlikte reddedilmişse yeni yüzey düzeltmesine izin veriyor. `empty` yalnız merkezin ölçülmüş güveni tam sıfırsa izin veriyor. Koşul kapalıyken etkin yeni yüzey miktarı sıfır. Normal boşluk onarımı ve geçerli geçmiş üzerindeki mevcut parlaklık müdahalesi korunuyor. Merkezin değeri mevcut paylaşımlı bellekten okunuyor. Statik örnekleme işlem sayısını değiştirmemek hız garantisi vermez.

İki vekil ağ, beş yöntem, 22 koşul, olay ve eş, 12 kare. V3, Elm ve Cedar kontrol satırları GitHub ile bütün alanlarda eşleşmeli. Altı kareyi birlikte ve tek tek değerlendireceğiz. Beklenti, ikinci ve sonraki karelerde yeniden kabul edilen geçmişi korumanın hareket izini azaltması. İlk karedeki yanlış karar korunabilir. Koyu aydınlanma, kararma, iki farklı anda parlama, düz ve renkli duvarda hareket ayrı tutulacak. Sonuçlar yalnız tanı değeri taşıyacak.

İncelenen PDF’nin SHA-256 özeti `39ee44e0a5fa70b4d63e1efc55d7fcbba57de33505a09e1181f6afaf29715d3a`. Shader dosyasının özeti `ccd8222bd2afc735a36367ae344be24f766f906a17343cdee18e46dfa6585c91`.
