# Harbor 3,00 · Tek kırmızı bayt ve işaret değişimi

**Axle’ın ek taşması, alt ağdaki 24 Hz gölgede dünya (69,72), ekran (57,72), 3. kare ve ilk açık yaşta.** Pinion’dan farklı tek bayt örtücülü dizinin kırmızısı. 8’den 0’a iniyor. Temiz eş değişmiyor. Hareket enerjisinin aynı kalmasının nedeni sonraki adımdaki kırmızı farkın işaret çevirmesi. Başka bir noktadaki kazanç bunu dengelemiyor.

## Açılma ve eş

Kayıt sırası 3364. Kamera hareketi nedeniyle aynı dünya konumunun ekran x’i değişiyor. 2. karede hareketli levha merkezi örtüyor. İki girişte renk ve hareket ilk açık kareden itibaren aynı. Örtülü karenin tablodaki renkleri [düzeltilmiş Harbor geometrisinden](HARBOR28FIX.md) üretilen **girdi** değerleri. Ham çıktı izleri ilk açık yaşta başlıyor.

|Kare|Ekran x|Olay girdisi|Temiz girdi|Olay / temiz hareketi|
|---|---:|---|---|---|
|2|63|251,49,89|12,14,18|(−10,−2) / (6,0)|
|3|57|6,7,9|6,7,9|(6,0) / (6,0)|
|4|52|6,7,9|6,7,9|(5,0) / (5,0)|

|Yöntem|Olay 3 → 4|Temiz 3 → 4|İlk taşma, kod|Artık adımı|Enerji|
|---|---|---|---:|---|---:|
|V3|0,8,7 → 0,8,7|0,8,7 → 3,7,7|0|−3,1,0|10|
|Pinion|8,7,8 → 0,10,9|6,7,8 → 2,8,8|+0,4252|−4,2,1|21|
|Pawl ve Ratchet|6,7,8 → 0,10,9|6,7,8 → 2,8,8|0|−2,2,1|9|
|Axle|0,7,8 → 0,10,9|6,7,8 → 2,8,8|−1,2756|+4,2,1|21|

Taşma ölçüsünde aynı yaş ve karedeki 3×3 temiz çevrenin parlaklık aralığını kullanıyoruz. Yalnız birlikte açılan tam dokuzlu geçerli. RGB8 üzerinde `Y=(2126R+7152G+722B)/10000`. Merkez bu aralığın altındaysa mesafeyi eksi, üstündeyse artı işaretle gösterdim. V3 mesafesi en çok bir kodken adayın mutlak mesafesi bir kodu **aşarsa** kayıtlı taşma sayısı artar.

3. karede Pinion ve Axle’ın dokuz temiz komşusu da (6,7,8), Y = 6,8596. Pinion Y = 7,2848. Axle Y = 5,5840. Yeni olay karanlık tarafta. Başlangıç kırmızı artığı +2’den −6’ya dönüyor. Sonraki artık −2’de sabit. Böylece iki adımın kırmızı kareleri de 16. İlk karenin mutlak RGB hata toplamı 4, hata kareleri toplamı ve renk hata kareleri toplamı 32’şer artıyor. Olaydaki en büyük karşıt renk adımı 11’den 3’e inse de iki değer de bir kodu aşıyor.

[33. seri hesabında](pawl33.py) Ratchet ile Axle aynı seçimi yapar. Ratchet taze artımı, Axle giriş kaymasıyla taze artımın toplamının yarısını iki geçişte uygular. Burada Ratchet temiz eşe ulaşıyor, Axle sekiz kodluk kırmızı düşüşle sınırı geçiyor. Ham RGB, gösterim içindeki ara değerleri veya hangi işlemin sıfıra kırptığını tek başına belirlemiyor. Yeni Vulkan ölçümü yapılmadı.

## Net sıfırın denetimi

İki ağda toplam 125.412 merkez, 627.060 adım, altı yaşta 80.788 tam 3×3 pencere ve 473.025 V3 sınır içi pencere-yaş örneği var. Tabloda Pinion’a göre değişen merkez-kareler ve taşma adresleri ayrı ayrı sayıldı.

|Yöntem|Olay değişimi|Temiz değişimi|Eklenen / giden taşma|Enerji kazancı / kaybı|
|---|---:|---:|---:|---:|
|Spindle|81|6|0 / 0|120 / 476|
|Capstan|1.040|639|0 / 0|4.469 / 6.787|
|Pawl|1|0|0 / 0|12 / 0|
|Ratchet|1|0|0 / 0|12 / 0|
|Axle|1|0|1 / 0|0 / 0|

`alt/shade/fps24` içinde Pinion 1.328, Axle 1.329. Sekiz koşulda 2.730 → 2.731. **Kalan yedi koşulda eklenen veya giden taşma sıfır.** V3 sınır içi filtresinden önceki ham taşma sayımında da aynı sonuç alındı. Üç 33a yöntemi o yedi koşulun tüm olay ve temiz baytlarında Pinion ile aynı. Sekiz koşulda bu üç yöntemin olay renk sıçraması ekleme ve silme sayıları da sıfır.

## Tekrar

[Betik](halocheck33.py) yalnız sabit [31a](evidence/harbor31a_score.json) ve [33a](evidence/harbor33a_score.json) kayıtlarını, ortak Harbor girdi tanımını ve aynı iki koşunun ham baytlarını kullanır. SHA-256 kimlikleri, V3 eşliği, adresler, yaş başına taşmalar ve tepe, hareket, mutlak, kareli, renk ve sıçrama sayıları denetlenir. [Kanıtta](evidence/halocheck33.json) `edits` değişen olay ve temiz adreslerini, `details` taşma değişen konumun altı yaşını ve gerçek temiz komşuları içerir. `--out` yalnız yeni dosya açar. Varsayılan çağrı sonucu mevcut kanıtla karşılaştırır.

```sh
source /workspace/scratch/env.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 4 python3 -B -m unittest -v test_halocheck33.py
taskset -c 4 python3 -B halocheck33.py
```

[Altı test](test_halocheck33.py) ve tam tekrar geçti. Geçici kayıt kökleri `/workspace/scratch/harbor31a/run` ve `/workspace/scratch/harbor33a/run`.
