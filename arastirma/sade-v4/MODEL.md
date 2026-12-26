# Sade V4 · Dört ağın kimliği ve çalışma alanı

26 Aralık 2026 · Kaynak `08e6440e` · [Sayısal sonuçlar](model_audit.json)

**Önce 1440p’de karşılaştır.** 2560 × 1440 girdide dört ağ da aynı iç boyutla çalışmak üzere planlanıyor. 1080p’de Silver OPTIMIZED, standart Silver’dan %5,88 daha fazla iç piksel kullanıyor. Bu farktan FPS, gecikme veya görüntü kalitesi tahmini yapılamaz. 1080p’yi ek bir sınav olarak tut.

| Girdi | Standart Silver | Silver OPTIMIZED | İki Small |
|---|---|---|---|
| 640 × 384 | 640 × 384 | 640 × 384 | 640 × 384 |
| 1280 × 720 | 1344 × 768 | 1344 × 768 | 1344 × 768 |
| 1705 × 960 veya 1708 × 960 | 1728 × 960 | 1728 × 960 | 1728 × 960 |
| 1920 × 1080 | 1920 × 1088 | 1920 × 1152 | 1920 × 1152 |
| 2560 × 1440 | 2560 × 1472 | 2560 × 1472 | 2560 × 1472 |
| 3840 × 2160 | 3840 × 2176 | 3840 × 2176 | 3840 × 2176 |

Model ölçeği 1. Her girdi için yüksekliği −64 ile +64 satır arasında birer satır değiştirerek üretim kodundaki `make_native_plan` işlevini çalıştırdım. 903 geçerli boyutun 256’sında iki Silver planının iç boyutu farklı. İki Small aynı boyutları kullandı. 16 geçersiz çağrı reddedildi. İki Small’ın planı 76, iki Silver’ınki 152 satır. Bunlar GPU komut sayısını göstermez. [Boyutlandırma kodu](../../third_party/mochizuki/windows/src/core/nr_native_plan.cpp#L73-L94) ve [çalışma zamanındaki model seçimi](../../third_party/mochizuki/windows/src/core/nr_runtime.cpp#L2495-L2564).

## İki kurulum arşivindeki gerçek dosyalar

İlk 2.1.20 ile Test 2’de incelenen 236 girdi aynı. İki standart ağırlık dosyası, iki Sade V3 programı ve RDNA 4 için sabitlenmiş 232 dosya doğrulandı. 52 Small ve 70 Silver SPIR-V dosyasının 88 ayrı ACO kaydıyla eşleşmesi geçti. İki bağımsız hesaplama, hem bu betikte hem üretimde kullanılan `MakeWeights` yolunda, aynı OPTIMIZED özetlerini verdi.

| Ağ | Toplam girdi | Fark dosyasında | Değişen bayt | Aileye ait post_blend_scale |
|---|---:|---:|---:|---:|
| Small | 255 | 41 | 115.644 | 0,76708984375 |
| Silver | 599 | 84 | 299.617 | 0,73974609375 |

Değişen bayt sayısı görüntü farkının ölçüsü değildir. Hesaplama programları da değişiyor. Bir ağın ağırlıklarını başka bir ağın programıyla çalıştırmak karşılaştırmayı geçersiz kılar.

Her pakette altı hata türünü iki ailede sınadım. Değişen veri baytı, eksik son bayt, fazladan son bayt, hasarlı fark başlığı, kısa model başlığı ve yanlış hedef özeti reddedildi. Ayrıca [mevcut CPU ön denetimi](../../tests/lemmylevni2/rdna4_219.py) 320 seçim birleşimini ve geçici kopyalardaki bozuk dosyaları sınadı. [Kip testi](../../tests/lemmylevni2/rdna4_modes219.py) 400 geçiş ve 800 temsili karede geçmiş kurallarını doğruladı.

## Tekrar çalıştırma

Linux, Python 3.10+, g++ ile C++20 ve OpenSSL geliştirme dosyaları gerekir. Güvenilen proje kökünde çalıştır. Yerel ZIP yollarını aşağıdaki iki dosya yerine verebilirsin.

```sh
python3 -B arastirma/sade-v4/model_audit.py \
  /mnt/data/Lemmylevni-2.1.20-Tam-Kurulum.zip \
  /mnt/data/Lemmylevni-2.1.20-Test-2-Tam-Kurulum.zip
```

ZIP vermeden çalıştırınca plan ve CPU kip sınaması yapılır. Paket kontrolü yalnız dosyalar verildiğinde çalışır. Çıktı JSON biçiminde standart çıktıya gider. Geçici derleme ve model kopyaları ayrı bir dizinde tutulur, işlem bitince kaldırılır. Girdiler ve oyun dizinleri değiştirilmez.

**Açık sınır.** Bu deney, geçerli pakette hangi ağların hazırlanabildiğini gösterir. Oyun sırasında hangi ağın gerçekten etkinleştiğini, piksel çıkışını ve kare süresini doğrulamaz. ACO kapalıysa veya dosya bozuksa standart ağa dönüş mümkün. Gelecek görüntü kıyasında etkin ağı aynı kareye ait kayıtla doğrula, ağ geçişi ve geçmiş sıfırlamasını ayrı dizilerde ölç. Bu bilgisayarda fiziksel Radeon yok.
