# P07m üzerinden derinlik ve hareket araştırması

D16, Neverball 1.6.0 içinde çalışan ve tüm açık panelleriyle sabitlenmiş FP32 öğrencidir. Oynanabilirlik kanıtlanmadı. Ticari bir modele veya eğitim sürecine bağlanmadan çalışır. Çalışan bir modelin varlığı, görüntünün daha iyi olduğu anlamına gelmiyor. Işık, malzeme, zaman ve normal oyun vetoları var. Gerçek Silver, fiziksel RX 9070 XT ve yerel Windows 5.1 kurulumu ölçülmedi. Araştırma arşivleri genel sürüm değildir.

[Sonuçlar](SONUC.md) · [Yeniden başlatma](DEVAM.md) · [Ön kayıt](ON-KAYIT.md) · [Girdiler](GIRIS.md) · [Ağırlık biçimi](BICIM.md) · [Oyun](live/README.md) · [Windows](live/KULLANIM.md) · [Ölçerler](measure/README.md) · [Görünüm kaydı](reference/README.md)

## Hangi kayıt hangi çalışma için?

* [D16 ağırlığı](models/D16.lnr), [D16 Windows kaynak paketi](live/D16-win.zip), [tek aday](candidate.json) ve [karar](state.json) birbirine bağlı. Linux ve Windows yürütücüleri ayrı. D16 için yazılımsal kare hızları Windows'a aktarılamaz.
* [D37 ağırlığı](models/D37.lnr) ve [D37 deneysel Windows kaynak paketi](live/D37-win.zip) aynı dalda sonraki çalışmadır. D37 hem tek hem çift ışıkla yeniden eğitildi ve aynaların arkasını geçersiz sayan tek geometri geçişini kullanır. Bir zip tek öğrenci içerir. Her paketi ayrı boş klasöre çıkarın. Kurulum yönergesi her ikisi için aynıdır. Aynı oyunda iki öğrenci koşulmaz.
* [Deney defteri](experiments/decisions.json) diğer denemeleri ve eksik ölçümleri ayrı tutar. Kısa easy çalışmaları altı kare içerir. Geniş çalışma 9 tek lamba, 9 normal ve 12 ardışık normal anı içerir. Farklar her oturumun kendi girdisine göre hesaplanır. Dev kümeleri ve önceki açık sınavlar kabul üretemez.
* [Deney kilitleri](lock.json) dört alan için aday kimliklerini, dışlamaları ve hazır bekleyen planları taşır. Henüz yeni, bağımsız aile kimlikleri veya mühür yok. Hiçbir bağımsız hedef açılmadı. [Tek kullanım kodu](reference/locks.py) eksik aileyle mühür oluşturmaz ve hedef okuyucusu çağrılmadan önce kalıcı kayıt bırakır.

## Yeniden hesaplama

Kök `arastirma/lnr/g2`. Araştırma için Python 3.12, NumPy 2.3.5 ve CPU PyTorch 2.8 kullanıldı. Test ve rapor için oyun kurulumu veya antrenman kareleri gerekmez. Dal kanıtı için Git çalışma ağacı gerekir. Komutlar yeni kodu çalıştırır. Eski piksel ağacının tam sayımını içeren denetimler önce 0747eb34 temiz kopyasında ayrıca çalıştırıldı.

```sh
G=s32/next/pixel/geometry_motion
python3 -B "$G/lnr.py" doctor
python3 -B "$G/lnr.py" test
python3 -B "$G/lnr.py" verify
python3 -B "$G/lnr.py" report
```

`manifest.json` kendisi dışındaki yeni dosyaları listeler. Dal karşılaştırması yalnız 100644 eklemelere izin verir. Eski 1.708 dosya ve yeni ağaç ayrı denetlenir. Eski denetleyiciye yeni dizini gizleyen değişiklik yapılmadı. `report` bağımsız sınavların hedefini okumaz. Aile satırları ile sunum izlerini tekrar hesaplar, model ve kaynak uyuşmazlığında durur. Ekran ham görüntüleri özel kaldığı için herkese açık denetim saklanan bölge ölçümlerine ve içerik özetlerine kadar uzanır.
