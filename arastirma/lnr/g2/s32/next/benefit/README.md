# Korunan ışık ve eşli etki denetimi

Yalnız daha önce açılmış ray2 ve Light32 aileleri gerileme amacıyla kullanılır. Yeni fiziksel bölüm, Silver ve oyun verisi burada okunmaz. İki alan, iki renk hattı ve her ölçü grubu bağımsız kalır. Her adayın ilk adımında eski denetimler ve B sınıflandırması hazırlanır, ardından aday yüklenir. G2 dizininden araştırma ortamında çalışır.

```sh
export PYTHONPATH=s32/next:s32:. PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m benefit.compare model.lnr sonuc.json.gz
python3 -m benefit.results sonuc.json.gz
python3 -m unittest benefit.test_benefit
```

`benefit.compare.brief(path)` eğitim veya yeniden çizim yapmadan ana sayıları döndürür. S32 tahminleri ve sabit α kayıtları özel .work/lumen/benefit/cache dizininde kaynak, veri, kodlama ve ağırlık özetleriyle saklanır. Eski ray2 ve Light32 manifestleri özgün kayıtla eşleşmelidir. Çıktı yolu var olan dosyanın yerine geçemez.

## Tanım

Tüm karşılaştırmalar HUD dışında, ilgili grubun aynı piksellerinde yapılır. FP32 doğrudan doğrusal RGB kullanır. sRGB8 hattında X ve nesnesiz eş önce sRGB8'e, sonra doğrusal RGB'ye döner. Çıktı da aynı çevrimden geçer. T iki durumda da doğrusal kalır. α kontrolü doğrusal X ile S32'nin doğrusal ve kırpılmış tahmini arasında, çıkış kodlamasından önce uygulanır. α=0, 0,05, 0,25, 0,50, 0,75 ve 1 tüm yöntemlerle aynı girdiyi görür.

Aile içinde ortalama mutlak hatalar E olarak ölçülür. B=E(X)−E(S32) ve A=E(X)−E(Y). En az 8 bağımsız aile ve aile başına 64 geçerli piksel gerekir. Eşli aile örnekleri 2027 tohumu ile geri koymalı 4.000 çekim, alt ve üst sınır %2,5 ve %97,5. B'nin alt sınırı hem 0,0001 hem tekrar farkını geçerse K=ortalama(A)/ortalama(B). Kararsız kazançta K null, hiçbir oran [0,1] içine kırpılmaz. Her çekimde aynı ailelerle A−0,90B, A−B ve Y−S32 yeniden hesaplanır. İlk eşik tanı amaçlı. Aile başına en kötü kayıp sınırı 0,001. Düşük destek karar vermez. Bir ölçünün iyileşmesi diğerlerini geçirmez.

Hedef etkisi b=T−X ve model etkisi a=Y−X. ‖b‖₂≥0,01 altında kalan koruma grubunda etki yönü hesaplanmaz. Bu piksellerde mutlak hata ayrıca kaydedilir. Kalanlarda kazanç Σa·b/Σb·b, enerji Σa·a/Σb·b, kosinüs Σa·b/√(Σa·a Σb·b) ve dik RMS ayrı. Her yön ölçüsü aile içinde hesaplanır, aileler eşit ağırlıkla özetlenir. Parlaklık, parlaklıktan arındırılmış renk ve 3×3 ortalamadan fark ile doku yönleri de aynı güçlü hedef maskesinde kaydedilir. Siyah ile gölge için T parlaklığı eşikleri 0,05 ve 0,2. Ek fiziksel gölge ve temas etiketleri yalnız Light32'de vardır.

Yüzey eşliği, görünürlük yaşı, eski örtücü rengi ve nesnesiz eş üzerinden ileri ve ters iz için G2 measure2 kullanılır. Gerçek gölge farkı dışlanır. age grupları o yaştaki RGB hatası, background grupları karşılaştırılabilir ikiz piksellerindeki RGB hatasıdır. Sönümün son karede kesildiği durumlar ayrıca işaretlidir. Yüzey yaşı 2→3 sıçraması dizinin ikinci karesine bağlı değildir.

## Sabit eşleme

Sürekli α yalnız eski ray2 geliştirmesinin iki ailesinin doğrusal FP32 g ortalamalarından belirlenir. Ailenin iki dizisi önce kendi içinde ortalanır. α, g(Y)/g(S32) değerinin [0,1] aralığına izdüşümüdür. Aynı α iki kodlama ve iki gerileme kümesinde kalır. Tekrar farkı artı 0,000001 toleransla eş güç koşulu her alan ve kodlamada ayrıca denetlenir. Geliştirmede eşitlik bile yeni ailelerde aynı gücü garanti etmez. İki geliştirme ailesi kalibrasyon içindir. Bu bölümde güven aralığı veya kabul yoktur.

18 basamak için önceki phase2 ölçerinin başlangıç fazı kullanılır. İki platonun kendi yanlılığı çıkarılır, pozitif ve negatif tepeler ayrı kaydedilir. Bu kısa karşılaştırma tam faz veya geniş çizgi sınamasının yerine geçmez.

## Kayıt alanları

- `sets[alan_kodlama].rows` her ailede yöntem için ham ölçü, destek, yön ve sönüm durumu.
- `summary` aile ortalaması ve aralığı. `baseline` özgün B ve güvenilirlik.
- `paired[Y]` K, eşli farklar ve en kötü aile. Sabit α'lar, G32 ve dondurulmuş α da aynı şemada.
- `contrast` X, S32, G32 ve dondurulmuş α için aday eksi denetim. Pozitif hata farkı kayıp.
- `alignment` yalnız geliştirmeden eşleme. `same_power` her eski gerileme kümesinde ölçülen eşlik.

## Ölçülen gerileme

İlk çalıştırmada dik hatanın birim testindeki tam sıfır karşılaştırması 6,89×10⁻¹⁷ yuvarlama farkıyla kaldı. Aynı doğrultudaki iki vektörün matematiksel dik hatası sıfır. Birim testinde float64 birimindeki komşu sayı farkı kullanıldı. Ölçer, araştırma eşiği ve sonuç dosyaları değiştirilmedi. Son çalıştırmada 5/5 test geçti.

ray2 FP32 genel B=0,01624246 [%95 0,01144048, 0,02139310]. Light32 FP32 B=−0,04304657 [%95 −0,06292521, −0,02372966]. Bu yüzden Light32 genel K tanımsız. Aşağıdaki aralıklar ray2'de aday MAE eksi S32 MAE. En kötü sütun aynı işaretle tek ailenin farkıdır.

|Aday|Hat|ray2 MAE|K|Fark %95|En kötü|Light32 MAE|
|---|---|---:|---:|---|---:|---:|
|[Pilot](pilot.json.gz)|FP32|0,032870|1,065212|[−0,001738, −0,000401]|0,000092|0,060905|
|Pilot|sRGB8|0,032920|1,064598|[−0,001716, −0,000396]|0,000079|0,060925|
|[C7](c7.json.gz)|FP32|0,033202|1,044756|[−0,002575, 0,001306]|0,004000|0,027690|
|C7|sRGB8|0,033286|1,042026|[−0,002523, 0,001346]|0,004025|0,027781|
|[D9](d9.json.gz)|FP32|0,034049|0,992649|[−0,000894, 0,001267]|0,003104|0,027603|
|D9|sRGB8|0,034132|0,989869|[−0,000863, 0,001308]|0,003091|0,027689|

Özgün S32'nin geliştirmedeki hedef doğrultulu kazancı 0,381914. Pilot 0,344958 için α=0,9032342976 geliştirme FP32'de eşleşti. sRGB8'de ve iki gerileme kümesinde eşleşme sağlanmadı. C7'nin 0,584343, D9'un 0,671971 değerleri aralık dışında. İkisi de α=1 ile sınırlandı. Bu karşılaştırmalar **eşit güç kanıtı sağlamıyor**.

|ray2 FP32|Sabit K|Hareketli K|Metal K|Taş K|Yaş 7+ K|İz 1|Ters iz 1|İz 2|Ters iz 2|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|C7|0,857557|1,261130|0,838758|0,755289|0,836047|0,002876|0,003949|0,001534|0,003002|
|D9|0,911389|1,077139|0,920146|0,806807|0,786353|0,003428|0,002791|0,002276|0,003349|

C7 ve D9'da genel ray2 K tarama sınırını aşarken taş ve yaş 7+ sınırın altında. En kötü metal kaybı tonozda C7 için +0,039102 ve D9 için +0,021690. Light32'de ham X, FP32 0,021682 ve sRGB8 0,021763 ile üç adaydan da düşük hatalı. D9'un ilk fazdaki 18 basamakta iki yanda ölçülen sıfır hale tepesi, maddi ışık ve iz kayıplarını telafi etmiyor. Bu sonuçlar nihai kabul için yeterli değildir.
