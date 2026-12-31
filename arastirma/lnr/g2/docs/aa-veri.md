# Neverball eğitim çiftleri ve bölüm ayrımı

[Eğitim ön kaydında](aa-on-kayit.md) belirtilen 16 bölümden toplam 48 eğitim çifti elde edildi. Daha önce kullanılan sekiz geliştirme bölümünde 24 çift vardı. Tüm çiftler [aynı anda çizim](oyun-hedef.md) denetimlerini geçti. Dışlanan bölüm veya değiştirilen örnek yok. Bu aşamada kör bölüm verisine erişilmedi.

[Doğrulama kaydı](../evidence/trainAA.json) bölüm adını, derlenmiş geometri özetini, yakalanan kare ve benzetim adımını içerir. Çıktıdaki X ve T özetleri satır sırası yukarıdan aşağıya olan RGB8 baytları üzerinden hesaplandı. T burada henüz küçültülmemiş 640×360 çizimdir. Modelin girişleri ve eğitim hedefleri için doğrusal dönüşüm ile örnekleme işlemlerini `game_target.pairs` uygular. Eğitime yalnız `trainAA` verilir.

|Denetim|Sonuç|
|---|---:|
|Farklı SOL dosyası|24/24|
|Farklı geometri özeti|24/24|
|Farklı X ve T özetleri|Her biri 72/72|
|X ile D, X ile B, T ile U, Z ile P|Her karşılaştırmada en büyük RGB farkı 0|
|Üç ayrı fizik adımı, oynanış sırası 24, 60, 160, girdi ve etkin işlem|24/24|

Sabitlenmiş Neverball kaynak sürümündeki SOL v9 yerleşimi kullanılır. Doğrulayıcı, derlenmiş konum dizisinin her ekseninden o eksendeki en düşük değeri çıkarır. Konumları 0,0001 birimlik ızgaraya yuvarlar, sıralar, tekrarları kaldırır ve SHA-256 özetini alır. Böylece malzeme, dosya sırası ve sabit öteleme farkları büyük ölçüde dışarıda kalır. Bu tarama benzer geometrileri, ortak parçaları veya paylaşılan oyun varlıklarını dışlamaz. Aynı bölümün üç karesi tek istatistik birimidir.

24 oturumun tümü Mesa 25.0.7 yazılım çizicisinde çalıştı. Oyun günlüğünde `mtrl/default` ve `default` için doku yükleme uyarıları görüldü. Yerine doku eklenmedi. Uyarılar X ve T'nin ortak oyun durumuna aittir. Köprü hata sayacı sıfırdı. Deney, varsayılan dokuların her ortamda aynı görüneceğini kanıtlamaz.

Yerel çiftler hazırken aşağıdaki komut eğitim ve geliştirme kayıtlarını tekrar denetler. Yeni yakalamalarda dosya yollarını uyarlayın. Zamanlamadan ötürü kayıtların özetleri koşular arasında değişebilir.

```sh
python aa_verify.py .work/scene2/.work/trainAA .work/scene2/.work/target05
```
