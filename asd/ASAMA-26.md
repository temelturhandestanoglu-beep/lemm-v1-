# 26. aşama · Aynı sayıda kayıtla hangi grafik ayarları kapsanıyor?

**İki kök imzasını kullanmak örnek kümesindeki 48 durumdan 32’sini karşıladı. Önceki yöntem 16’sını karşılıyordu.** Yeni seçim normal RGBA8’deki sekiz eşleşmesini kaybetti. Bu fark, uygulamanın hangi ayarları kullandığını bilmenin önemini gösteriyor.

16 Aralık 2026 · [Kod](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/f4ea56c1c30b98f94d7961e9edb7daca1ee92cd5/asd) · [Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49748422520) · [Seçili günlük](kanit/49748422520-AC.txt) · [Ana rapor](RAPOR.md)

## İki hazırlık yöntemi

Her hazırlık 20 aynı hesaplama durumunu ve 32 grafik durumunu içeriyor. Her ikisinde de dört piksel programı için karıştırma açık ve kapalı seçenekleri var.

| Hazırlık | Kök imzası | Dahil edilen biçimler | RGB10A2 | RGBA8 sRGB | RGBA8 UNORM |
|---|---|---|---:|---:|---:|
| Önceki | Gömülü | 28, 10, 24, 87 | 8/16 | 0/16 | 8/16 |
| İki imzalı | Gömülü ve motor | 24, 29 | 16/16 | 16/16 | 0/16 |

Sütunlar [48 grafik denemesini](ac_ref.h) gösteriyor. Her biçim için iki imza, iki karıştırma seçeneği ve dört program denendi. Bu yapay dağılım her seçeneğe eşit ağırlık veriyor. Önceki yöntemin içerdiği iki ek biçim olan RGBA16 FLOAT ve BGRA8 UNORM bu karşılaştırmaya alınmadı. Sonuçlardan iki yöntemin tüm uygulamalardaki sıralaması çıkarılamaz.

[Karşılaştırma](phase26.py) her AMD hedefinde tam WARP kaydını ve altı ayrı alt kümeyi derledi. Her grafik tanımına karşılık gelen anahtarı, alt kümelerde bulunduğu konumlardan geri çıkardı. Grup sırası veya SQLite satır numaraları kullanılmadı. Önceki hazırlık için 16 anahtar ve 32 değer, iki imzalı hazırlık için 32 anahtar ve 64 değer eşleşti. Geri kalan anahtarlarda ve değerlerde kesişim yoktu. Üç AMD hedefinin sonuçları aynıydı.

| Tek çalışmadaki AMD çıktısı | Önceki, bayt | İki imzalı, bayt | Önceki, saniye | İki imzalı, saniye |
|---|---:|---:|---:|---:|
| RDNA 4 | 401.408 | 401.408 | 0,2135 | 0,2519 |
| RDNA 3 | 425.984 | 405.504 | 0,2247 | 0,2254 |
| RDNA 2 | 421.888 | 409.600 | 0,2158 | 0,2347 |

Her iki SODB 589.824 bayt. Süreler tek Windows çalışmasındaki çevrimdışı AMD derleyici işlemlerini gösteriyor. Oyun açılış süresi ve kare süresi ölçülmedi.

## Örtük imza

Aynı 24 işlemde D3D12 çağrısına kök imzasını açıkça vermeyip gömülü imzayı kullandırdık. WARP 24/24 durum oluşturdu. Cihazın iki ortak kaydı dahil 26 SODB anahtarı da açıkça verilmiş gömülü imza yoluyla eşleşti. İki ortak kaydı çıkarınca RDNA 4, 3 ve 2’nin her birinde 24/24 PSDB anahtarı ve 48/48 değer aynı çıktı. [Motorun farklı imza oluşturması](ASAMA-25.md) ayrı durum.

## Sayım hatası ve tekrar üretim

[Seçici](ab_plan.py) atlananlar arasında yalnız köksüz programları sayıyordu. Tek başına tepe programı, dört piksel programı, iki olası tepe programıyla belirsiz dört piksel programı ve uyumsuz bir kök ile dört piksel programı için eski sayaç dört kez sıfır döndürdü. Şimdi gerçek seçimde kullanılan benzersiz programları toplamdan çıkarıyor. Dört sonuç sırasıyla 1, 4, 6 ve 5. Geçerli grafik eşleri ve hesaplama programları değişmedi.

- Yerel [ac_test.py](ac_test.py) 250 rastgele anahtar düzenini geri kurdu ve 500 bozuk alt kümeyi reddetti. Windows üzerinde yalnız tepe veya yalnız piksel verilen beş gerçek programın tamamı kullanılmamış sayıldı.
- [İş akışında](../.github/workflows/asd.yml) örnek işi önce Z ve AA’yı, ardından [phase25.py](phase25.py) üzerinden AB ve AC’yi çalıştırıyor. Agility 1.621.0 ile [25. aşamanın kaynakları](ASAMA-25.md) kullanıldı. Geçici toplama sonrası uygulama listesi boştu. Aynı kaynak kümesinde çalışma öncesi ve sonrası veritabanı özetleri eşleşti.

Ürün kodu, kurucu, gecikme ayarları ve kullanıcı bilgisayarı değişmedi. Gerçek bir oyundaki takılma etkisi bilinmiyor.
