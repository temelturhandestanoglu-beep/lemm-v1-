# Üçüncü katkı için yeni deneyler

[Ön kayıt](PLAN.md) · [Kapalı form](secant.json) · [Doğrusal öğrenme](fit.json) · [RGB sınırı](headroom.json) · [İki adayın program kimliği](build.json)

Bu çalışma eski Small 310.9.16 panelleri üzerinde üçüncü katkı kestirimidir. Hareketli V4 kalitesi, fiziksel kart ve Silver hakkında doğrudan sonuç vermez. NVIDIA'dan alınan N3 hedefi ile kaydedilmiş Mochizuki A3 farklıdır. X, A1 ve A2 ağın o görüntüdeki ardışık gerçek geçişlerinden okunur. Bunlar Sade’nin dönüşümlü güncellediği yuvalar değildir.

## Başarısız ilk denemeler

Kiriş, Yay ve Ortak için N3 uzaklığı sırasıyla 4,667, 4,828 ve 4,345 RGB kodu oldu. Üçü de V3’ün bu görüntülerden hesaplanan 4,059 değerinden kötü çıktı. İkinci artımı doğrudan bir kez daha uygulamak 3,860 verdi. Ancak V3 formülüne göre 288 bölgenin 203’ünde hata büyüdü. [Karo kayıtları](secant.json) kayıpları ayrı tutar.

## Öğrenilen yanıt

[fit.py](fit.py) üç stilin 32'şer ayrı konumunda yalnız A3−A2 artımını öğrenir. Her konum bütün stillerde aynı taraftadır. Sabit kesim terimi yok. RGB artımının ortalaması ile renkten gelen sapmalar üzerinde ayrı katsayılar kullanılır. Girdideki parlaklık, renklilik ve artım büyüklüğü her yön için dört özelliği belirler. Özelliklerin normal denklemine örnek başına 0,001 düzenleme eklenir. Sıra duyarlılığı cezası fark bloğunun karesini dörtle çarpar. Katsayılar N3 veya V3 üzerinden hesaplanmaz. Sayılar daha önce incelenmiş tek bir sahnenin eğitimden ayrı 96 konumu × 3 stil içindir.

| Sonuç | N3 RGB RMS | A3 RGB RMS | Etki RMS | Kenar hata RMS | N3'te kötü bölge |
|---|---:|---:|---:|---:|---:|
| V3 formülü | 4,059 | 3,892 | 14,341 | 3,044 | — |
| Gerçek A3 | 2,017 | 0 | 16,834 | 2,337 | 1 |
| Simetri | 3,400 | 3,196 | 16,405 | 3,017 | 91 |
| Sıra cezası olmadan | 3,178 | 2,944 | 16,436 | 3,283 | 80 |
| Pergel | 3,330 | 3,120 | 16,409 | 3,041 | 81 |

[headroom.py](headroom.py) sonucu doğrudan kod aralığına kırpmak yerine her kanalın erişilebilir sınırına göre hesaplar. Tahmin c, o yöndeki mesafe r ise c·r/√(r²+c²) uygulanır. Sıfır uzaklıkta sonuç sıfırdır. İlk doğrusal tahminlerde 261.010–265.987 merkezde en az bir kanal yasal aralığın dışına çıkmıştı. Yeni kuralda bu sayı sıfır. Bu özellik tek başına haleyi, gölge kaybını veya yerel renk hatasını önlemez.

Sıra cezasız yöntemin N3 ortalaması en düşük, ancak kenar hatası daha büyük ve iki artımın yer değiştirmesi çıktıyı 2,398 RMS kod değiştiriyor. Pergel'de değişim 0,433, Simetri'de sıfır. Bu bir sıralama duyarlılığı sınamasıdır. Gerçek hareketli görüntü dalgalanması ayrı ölçülmelidir. En kötü N3 bölgesi üçünde de standard stilinde satır 0, sütun 3. **Hiçbiri geçiş onayı almadı.**

## SPIR-V kapsamı

[build41.py](build41.py) yalnız Spar'ın V4 gösterim işlevini değiştirir. İki sabit 3,00 adayı ayrı derlenir. Normal shader'da statik görüntü okuması 102’den 100’e iner. 71 görüntü getirme, 47 yazma ve 18 iş grubu bariyeri sabit kalır. Açık programda 391 toplama ve 313 çarpma yerine Pergel'de 294 ve 244, Simetri'de 292 ve 244 bulunur. Yardımcı işlevlerin kaç kez yürütüldüğü, döngüler, bellek bant genişliği ve GPU zamanı bu sayımdan çıkarılamaz.

```bash
source /workspace/scratch/env.sh
cd /workspace/sade/arastirma/sade-v4/mochi/three
python3 -B -m unittest test_secant test_fit
for test in secant fit headroom; do
  python3 -B "$test.py" /workspace/scratch/data "$test.json"
done
python3 -B build41.py /workspace/scratch/spar36/spar/v.comp /workspace/scratch/mochi40/three --verify
```

Kayıtlar yazılmışsa betiklerin aynı çıktıyı üretmesi gerekir. Derleme yeni klasörde yapılacaksa ayrı çalışma kopyasında yeni bir yapı kaydı kullanılmalıdır. [Sabit girdilerin kimliği](../../koruma/pins.json) dokuz panel içindir. Kaynak görüntüleri ve ikili dosyaları repoya eklemiyoruz.
