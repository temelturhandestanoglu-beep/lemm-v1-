# 2.2.2 performans karşılaştırması

2.2.1 ve 2.2.2 için aynı girdileri kullanınca, kabul edilen sabit XeFG çarpanı değişiminde iki kapatıp açma döngüsünden biri kalktı. Geçerli F5 hareketinde aynı karede üzerine yazılacak doku artık temizlenmiyor. NR tarafında tamamlanmış iş için bekleme çağrısının yerini durum sorgusu aldı.

Bu testler CPU üzerinde işlem sayısını ve koruma davranışını ölçer. Oyun FPS’si, giriş gecikmesi, monitörde görülen kare sayısı ve fiziksel GPU süresi ölçülmedi.

## Sonuçlar

| Sınama | 2.2.1 | 2.2.2 |
|---|---:|---:|
| XeFG, 48.128 kabul edilen değişimde kapatıp açma döngüsü | 96.256 | 48.128 |
| Kabul edilen değişim başına pasif ya da beklemede geçen değerlendirme adımı, p95 | 23 | 12 |
| XeFG, 48.128 reddedilen değişimde kapatıp açma döngüsü | 48.128 | 0 |
| Reddedilen değişim başına pasif ya da beklemede geçen değerlendirme adımı, p95 | 11 | 0 |
| XeFG, 14.336 kez aynı çarpanı seçerken ek döngü | 0 | 0 |
| 188.416 geçerli F5 karesinde hareket dokusunu temizleme | 188.416 | 0 |
| 32.768 geçersiz hareket karesinde zorunlu temizleme | 32.768 | 32.768 |
| 40.960 geçerli FidelityFX karesinde gereksiz temizleme | 0 | 0 |
| Tamamlanmış 98.304 Vulkan işinde bekleme API’si çağrısı | 98.304 | 0 |
| Henüz bitmemiş 24.576 işte bekleme API’si çağrısı | 24.576 | 24.576 |
| Tüm Vulkan denemelerinde ek durum sorgusu | 0 | 131.072 |
| Korunan zaman aşımı / kayıp aygıt sonucu | 8.192 / 8.192 | 8.192 / 8.192 |

## Ölçüm yöntemi

- **XeFG.** Black Flag kaydındaki 3× → 2× → 5× → 4× → 2× → 3× sırasındaki beş değişim ile 2×–8× aralığındaki 49 sıralı çifti 1.024 tur sınadık. Her değişim bağımsız başlıyor. Sağlayıcı bir grupta kabul, diğerinde geçersiz argüman dönüyor. Her denemede 40 kez durum değerlendirilip uygun olduğunda çarpan uygulanıyor. Sahte saat adım başına 12 ms ilerliyor. Böylece deneme, ret sonrası bir saniyelik bekleme dolmadan bitiyor. p95 için sıralı dizide üst tam sayıya yuvarlanan yüzde 95 sırasını aldık. Bir adımın süresi oyunda ölçülmedi. On karelik mevcut koruma, kabul edilen çarpan ve yeniden deneme koşulları korunuyor.
- **F5 ve FidelityFX.** Her 64 karede 46 geçerli F5, 10 geçerli FidelityFX ve 8 geçersiz hareket girdisi kullandık. Her adım önceki içeriği geçersiz bir değerle başlatıyor. Gerçek `RecordMotion` kodu her geçerli durumda doğru motorun yazdığı değeri ve her geçersiz durumda sıfırı bırakmalı. Kaynak durumunun, ilk geçerli hareket bilgisinin ve derinlikli / derinliksiz akışın denetimi de var. Bu kapsam piksel eşitliğini tek başına doğrulamaz.
- **NR.** 131.072 ağ yuvası denemesinde 16 girdinin 12’si tamamlanmış, ikisi bekleme sonunda hazır, biri zaman aşımı, biri aygıt kaybı. Önceki sürüm tamamlanmış bir işte de hemen dönebilen `vkWaitForFences` işlevini çağırıyordu. Yeni sürüm önce `vkGetFenceStatus` çağırıyor. Bekleyen işte ikinci çağrı gerekiyor. Toplam Vulkan çağrısı bu dağılımda 131.072’den 155.648’e çıkıyor. Gerçek kazanç, hazır iş oranına ve sürücünün iki çağrıya harcadığı süreye bağlı. Bekleyen işlerde 250 ms sınırı aynı.

## Tekrar çalıştırma

Test, `f17dd898831cc2cecc59f5cb239c76c3a0a3420b` kaydındaki altı kaynak dosyanın SHA-256 değerini doğrular. İki sürümde de aynı test sürücüsüyle gerçek menü, XeFG durum yönetimi ve sabit çarpan uygulama bölümleri, hareket kaydı ve ağ yuvası bekleme kodu derlenir. C++20 destekli g++ ve Python 3 gerekir. Ağ erişimi ve kişisel günlük gerekmez.

```bash
python3 -I -B tests/lemmylevni2/compare222.py
python3 -I -B tests/lemmylevni2/compare222.py --sanitize
```

Sığ bir depo kopyasında ilk komuta `--baseline ../baseline` ekleyip 2.2.1 kaynak dizinini gösterin. İki sürümü de eski koda ayarlayan `--baseline ../baseline --candidate ../baseline` denetimi bilerek başarısız olur. Menü, hareket veya NR parçası tek başına eski koda döndürüldüğünde ilgili kontrol de başarısız oldu. Yerel AddressSanitizer ve UndefinedBehaviorSanitizer sınaması üç tekrarda aynı sonuçları verdi. Yerelde sızıntı algılama kapalıydı.

## Oyun kayıtlarının sınırı

2.2.1 kayıtlarında Call of Duty 2 için menü kapalı ve XeFG 2× açıkken FidelityFX döneminde 2.400 kaynak kare / 36,301 saniye, F5 döneminde 1.800 / 28,947, FidelityFX’e dönünce 600 / 9,073 görüldü. Sırasıyla 66,11, 62,18 ve 66,13 kaynak kare/sn elde ediliyor. Sahne sabitliği bilinmiyor. Bu gözlem aynı sürümde motor değiştirmeyi anlatır. 2.2.2 için gerçek oyun kazancı henüz bilinmiyor.

Sürümler arasında oyun karşılaştırması aynı kayıt noktası, kamera hareketi, çözünürlük, görüntü modeli, NR gücü, hareket motoru ve çarpanla yapılmalı. İlk hazırlığı sürekli oynanıştan ayrı kaydedip kaynak hızı, kare aralığı p95/p99, 50 ms üzeri aralık sayısı ve gerçek ek sunumları ayrı değerlendirmek gerekir.
