# A5 maliyet deneyi, çalışma öncesi kayıt

A1 sabit kalır. Yeni öğrenme, sıralamaya katılım ve sınav kümesine erişim yoktur. Bu deneyde etki ve maliyet için tek değişkenler aşağıda sabitlenmiştir. Amaç, ağı değiştirmeden korunabilen işlemlerle bilgi atarak ucuzlayan yolların farkını ölçmektir. Bir sonraki adım için tercih veya kabul kararı üretilmez.

|Kısaltma|A1'e göre tek değişiklik|Ön hipotez|
|---|---|---|
|narrow|Her iki gizli katmanda, sonraki ağırlık matrisinin her giriş sütununun mutlak toplamı en yüksek 8 kanalı koru. Puanlar özgün matrislerden hesaplanır.|Evrişim işlemi azalır, birlikte çalışan kanallar kaybolduğunda RGB hatası artar.|
|local|Geniş alan ortalamasını ve karşılık gelen üç giriş sütununu kaldır.|Havuzlama maliyeti düşer, aydınlatma hatası artar.|
|half|2×2 ortalamayla girdiyi küçült, aynı ağı 32×32 çalıştır, yalnız düzeltmeyi çift doğrusal büyüt.|Evrişim piksel sayısı dörtte bire düşer, özgün görüntü kalsa da doku hatası artar.|
|groups|Ortadaki 12×12 karışım matrisinde yalnız iki 6×6 köşegen bloğu tut. İki grup evrişim kullan.|Karışım işlemi yarılanır, kanallar arası bilgi kaybolur. Küçük şekillerde çağrı ek maliyeti baskın olabilir.|
|reuse|Her ReLU sonucunu girişinin tamponuna yaz.|İki ara sonuç için ayrı ayırma önlenir. Çıktı korunur.|
|fuse|Son iki işlemi tek addcmul çağrısına indir.|Çarpım ara tamponu önlenir. Çıktı korunur.|

Tüm kollar için PyTorch CPU FP32, tek iş parçacığı, tek gerçek zaman adımı başına tek görüntü, sabit 64×64 çıkış, 160 geliştirme karesi, aynı HUD bileşimi ve parlaklık sınırları kullanılır. Doğrulama, zamanlama dışında kalır. Hazırlık her yöntem için 120 çağrıdır. Üç eşli ölçümde A1 ve değişken aynı diziyi AB, BA ve AB sırasıyla işler. Zaman, model girdisinden kırpılmış görüntüye kadar duvar saatidir. Veriyi okuma, ağırlık budama ve raporlamayı kapsamaz. Özellikle bu küçük CPU yükü fiziksel GPU veya oyunu temsil etmez.

RGB MAE ve doku hatası her sahnede HUD dışında T'ye göre ölçülür. Doku, lineer parlaklıktan 3×3 kutu ortalamasının çıkarılmasıdır. Sahnelere eşit ağırlık verilir. Son iki kol özgün kolla aynı p99 ve en büyük FP32 hata sınırlarını sağlamalıdır. Diğer işlemler bilinçli kayıplardır. MAC yalnızca 1×1 evrişimlerin toplam çarp-topla sayısıdır. Sürelerle birlikte okunduğunda çağrı, havuzlama, belleğe erişim ve ara ölçekleme bedelleri görülebilir. Bellek hesabı yalnız bazı geçici tensörlerin kuramsal boyutlarını verir.

`python -m model.cost` komutu `.work/full/dev` ve `model/A1.lnm` gerektirir. Koşu özeti `.work/runs/<kimlik>/cost.json` olarak yazılır. Süreler aynı ortamda bile değişebilir. Üretim oynatıcısı değiştirilmez.
