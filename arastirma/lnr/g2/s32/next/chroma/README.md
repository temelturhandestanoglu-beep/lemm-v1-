# Eşparlak nesne renkleriyle kare ölçeri eğitme

[Ön kayıt](ON-KAYIT.md). R17'deki iki uzmanın katsayıları ve çıkarım yolu aynen kalır. Değişen yalnız 32×32 örnek kafesindeki RGB değerlerinden tek bir karışım katsayısı hesaplayan kare ölçeridir. Önce ve sonra uzmanların bağlı parametre özeti eşleşmek zorundadır. Eğitilen besleme şeması ve dosya biçimi R17 ile aynıdır. Çıktı ağırlığı son 1.600. adımda sabittir.

Eğitim kaynakları eski ray2'nin 16 eğitim dizisi ve yönü ile rengi değiştirilmiş aydınlatma eşleri, Light32'nin 16 eğitim dizisi ve field eğitim bölümünün hareketli dizileri ile kontrollü eşleridir. Bu görevde ışık hedeflerinin renkleri birleştirilmez. Ölçer yalnız aydınlatma ailelerinin sınıfını ve aynı sınıfta tutarlılığı öğrenir. ray2 hedefi 1, Light32 ve field için 0. Alan sınıfını doğru bulmak, fiziksel düzeltmenin doğru olduğunu kanıtlamaz. Hareketli nesne maskesi yalnız eğitim örneği üretimi ve geliştirme tanısında kullanılır. Çıkarım için maske sağlanmaz.

## Örnekler ve kayıp

391, iki kolda aynı yeni Adam ve aynı örnek sırası. İlk 1.200 adımda 0,003, son 400 adımda 0,00075 öğrenme hızı. Her adımda 10 ray2, 9 Light32 ve 5 field karesinden rastgele 256 nokta seçilir. Aynı noktaların dokuz sürümü X, nesnesiz X₀, gri nesne ve altı renkli nesnedir. Tam doğrusal ve sRGB8 çevrimli örnekler aynı havuzdan gelir.

Her RGB birim ekseninden o eksenin Rec.709 parlaklığı üç kanalda çıkarılır. Her iki işarette de renksiz merkezden başlayıp RGB küpü sınırına kadar gidilebilecek mesafenin %98'i alınır. Böylece gerçek X parlaklığı piksel başına korunur. Birim deneyi nesne dışında değişiklik olmadığını ve parlaklık farkının 0,000001 altında kaldığını sınar.

Ölçerin karışım öncesi çıktısı z, geçit değeri [0,1] aralığına kırpılan 0,5+z. İki kolda sınıf kaybı z/0,35 üzerinde ikili çapraz entropidir. Her z için X₀ değerinden yumuşatılmış mutlak sapma 0,07 ile çarpılarak eklenir. R27 ayrıca dokuz geçitten en büyük ve en küçük değerin farkını 0,32 ağırlıkla cezalandırır. Değişiklikler en kötü karede değil, her örneğin dokuz sürümü içinde ölçülür. Logit farkı terimi, geçit doygunluğunda bile renk duyarlılığına gradyan sağlar.

## Uygulama

G2 dizininden ve araştırma ortamından yeni özel çıktı köküne yazılır.

```sh
export PYTHONPATH=s32/next:s32:. PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -P -m chroma.fit .work/chroma-new
python3 -P -m unittest chroma.test_chroma
python3 -P -m chroma.diagnose .work/chroma-new .work/chroma-new/dev.json.gz
```

Yalnız geliştirme tanısında [ilk ölçer deneyinin](../benefit/diagnostic/README.md) aynı eşparlaklık işlemiyle bağımsız eşleşme denetlenir. Dönüştürmenin ardından sRGB8 kodlama yeniden uygulanır. `error` sınıf hedefinden mutlak sapma ve `twin` X ile X₀ geçit farkıdır. `swing` yedi renkte en yüksek geçit ile en düşük geçidin farkıdır. `flip` bu aralığın 0,5 eşiğini kestiği kare oranıdır. İlk iki ölçüde bütün kareler, son ikisinde yalnız nesnenin ızgara üzerindeki kareleri alınır. Her dizi eşit ağırlıktadır. Eski ray2 geliştirmesindeki dört dizi yalnız iki bağımsız ailedir. Kabul çıkarımı yapılmaz.

## Sonuç

İki eğitim aynı örnek sırasını kullandı ve iki birim testi geçti. [R26 kaydı](r26/result.json) ile [R27 kaydı](r27/result.json) 1.600 adımın sonunda dışa aktarılan modellerin kimliklerini, sıralama özetlerini ve her yüz adımda alınan kayıp terimlerini içerir. [Geliştirme ölçümleri](dev.json.gz) tüm dizi sonuçlarını ve iki kodlamayı ayrı tutar.

|Alan|Kare ölçeri|FP32 renk açılımı|sRGB8 renk açılımı|FP32 ikiz farkı|FP32 sınıf sapması|FP32 eşik geçiş oranı|
|---|---|---:|---:|---:|---:|---:|
|ray2|R17|0,549589|0,548258|0,000239|0,000637|0,569444|
|ray2|R26|0,252322|0,251377|0,004014|0,006304|0,208333|
|ray2|R27|0,130076|0,129463|0,004847|0,016001|0,027778|
|Light32|R17|0,531108|0,530571|0,034927|0,048270|0,553571|
|Light32|R26|0,302881|0,303504|0,022814|0,027236|0,291667|
|Light32|R27|0,236189|0,236976|0,021425|0,026284|0,208333|
|field|R17|0,171621|0,171708|0,017737|0,017254|0,078125|
|field|R26|0,034128|0,034095|0,004515|0,004565|0,036458|
|field|R27|0,027766|0,027773|0,001943|0,002630|0,020833|

**Tüm alanlarda koruma sağlanamadı.** R27'de renk duyarlılığı üç alanda da düştü. Gerçek ikiz farkı ve sınıf sapması yalnız ray2'de yükseldi. Light32'deki 0,236189 ortalama açılıma rağmen tek tek dizilerin %95 yüzdeliklerinin ortalaması 0,78285. Yüksek duyarlılık örnekleri sürüyor. R27'de sınıf kayması eski ray2 malzeme kazanımını da olumsuz etkileyebilir. Bu deneme tek başına görüntü veya oyun onayı vermez.
