# Araştırma devri

G2 kökünde tek devam komutu

```sh
python3 -B s32/next/pixel/lnr.py continue
```

Sonuçlar `.work/pixel` içine yazılır. Çalışma kendini yeniden başlatmaz. Önce P20 ile uzak ışık ve kapalı kaynak arasındaki karışmayı ölçer. `wide/focus.py` sekiz geliştirme profilini aile bazında dengeler, P17'ye göre en kötü çift farkını izler. 204×204 fiziksel örneklemede 16×16 merkezde 94 piksel pay vardır. Sonraki P17 taramasında mesafe çiftlerinde fiziksel örnekleme sıklığı 1 ile 3 arasında. Her yeni ölçümde önceki P17 hatasının en hızlı değiştiği aralık, genişliği de dikkate alınarak ikiye bölünür. Bir çağrı en çok sekiz yeni ölçüm yapar. `--one` tek işlem dener. Ölçülen dosyaların özetleri denetlenir. Kimliği bozuk sonuç yeniden kullanılamaz. [İlk sekiz ölçüm](evidence/reach1.json). Büyük eğitim bankaları olmadan da bu tanı çalışır.

| Kayıt | SHA-256 |
|---|---|
| Korunan R42 ağırlığı | `073bdf069e338602ce8484b0ce1a785618dfbeef95a72cad7fe28f8a59ab403e` |
| P07m, en kapsamlı paket denetimi | `e7f694da96ac23a230699f875fb716ba4e001dda86ac7e4b09e98695aba5605e` |
| P17, son Windows kaynak paketi için ağırlık | `3b8da5b4f8059a6e1ecc0540f69656dd52842756b317dff556f1eb86985dfafb` |
| P17D3, geniş alan denemesinin yerel paket kimliği | `da34710b82ea02fe576184819fb359b577a229b9b8a240beb5ce2f1f31b8f023` |

Son eğitilen ve canlı çalışan P20 ağırlığı [tek dosyada](wide/p20.lnp). SHA-256 `8189d5646c818124dd33506de9166e795b6fe58d51cb26d9fb59a86cfed08bf3`. Canlı çalışma kimliği `2156a691de6514bb65df00ff5ccb34fdbba148d822919054b4604b682a1fff29`. Son doğrudan LNG3 denemesi P19-11 ağırlığı [eğitim kaydında](evidence/p19-11.json). Önceki P17D3 ile dağıtılabilir P17 kaynak arşivini karıştırmayın. Ayarlar ayrıdır. P17D3'te geniş aralık için canlı çalışma ve aritmetik eşlik doğrulandı. Karşılıklı normal oyun Taa testi yok. Kabul edilen, doğrulanmış en iyi veya Silver'a ölçülerek yaklaşmış bir aday yok.

İlk açık veto R42 ray2 genel ve hareket hatası. P07m R52 metal ve taşı tutarken genel MAE 0,033392, R42 0,031583. Light32 ikinci karede P07m ters iz 0,005075, R52 0,000169. [Ayrı yaşlar ve kontroller](OLCUMLER.md). Daha geniş bağlam uzak ışığı buluyor fakat sınırın ötesindeki ilgisiz renkleri de taşıyor. Bu nedenle P20 yakın yolu koruyup geniş örnekleri yalnız aydınlatma başlığında öğrenilmiş yerel katsayıyla kullandı. Sabit üç piksel ve yakın bir / uzak üç koşulları [aynı açık iki olayda](evidence/multiscale.json) ölçüldü. Yeni başlık yoğun ışık değişiminde etkili oldu. Nötr bölgelerde ve sRGB8 izlerinde kayıp sürüyor. Sıradaki ölçüm, geçişin hangi görüş alanı ve konumda bozulduğunu belirler. Görünürlük bilgisi olmadan tam olarak çakışan örneklerin ayrımı beklenemez.

Donanım ve referans bekleyen konular CPU araştırmasından ayrı. Yeni fiziksel, geometri, oyun ve Silver sınavları kilitlenip tüketilmedi. Gerçek Windows x64 RX 9070 XT ölçümü, bağımsız görüntü ve GPU izleyici kayıtları, 1080p/1440p, iki uzun oturum ve iki lisanslı Silver yakalaması olmadan kabul ilerlemez. [Çalıştırma ve yeniden üretim](README.md). [Önceki paket](../delivery/r42-win-source.zip) korunur. Ana ürüne aktarım ve yayın yok.
