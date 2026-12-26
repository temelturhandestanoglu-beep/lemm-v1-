# Lemmylevni 2.1.20 geliştirme ve doğrulama kaydı

Temel 2.1.19 finali `08e6440e`. Çalışma dalı `work/lemmylevni-2.1.20`. Bu dalda tam kurulum yalnız test için üretilir. Etiket ve yayın yok. [Mochizuki hotfix kapsamı](mochi/README.md). Durum tablosu ölçümün hangi soruyu cevaplayabildiğini gösterir.

## On dört çalışma başlığı

| # | Konu | Değişiklik ve yerel kanıt | Açık doğrulama |
|---|---|---|---|
| 1 | Kare takibi | `Trace220.h` ve `PresentExperimental.h` kayıt isteğini, retleri, kesmeyi ve doğrulanmış güncel kareyi ayırıyor. `tests/trace220.cpp` 262.144 gözlemi denetliyor. | Çıkış ekranını ya da işleme ulaşmadan atlanan sunumları ölçmüyor. |
| 2 | Eski CoD oyunlarında patlama, yara ve bulanıklık | `cod220.py` 500 geçici efekt ile 500 sahne değişimini ve iki okuyucuyu denetliyor. `tests/sade217.cpp` hareket kayıplı ve kayıpsız üç efektin ardından altı temiz kareyi karşılaştırıyor. | Gerçek oyunda NR kesintisinin hangi katmanda olduğu açık. Eski F5 koruması kapalı. |
| 3 | İlk açılış ve düşük FPS | `DlssNr_Menu.cpp` artık istenen seçimle birlikte etkin FP8 ağını da gösteriyor. `incele220.py` hazırlık, önbellek ve kaynak kare hızını ayrı gösteriyor. | Kalıcı düşük FPS için aynı kayıt noktası, model ve ayarlarda iki açılış gerekiyor. Standart Small ve Silver ayrımını çalışma zamanı arayüzü vermiyor. |
| 4 | Black Flag | Ağ ve tüm Vulkan işleminin gecikmeli ortalamaları, ölçüm kimliği ve iş sayısı ayrı kaydediliyor. | 2.1.19 test kaydı artışın kaynağını tek başına göstermiyor. |
| 5 | Vulkan belleği | `MochizukiNrRuntime.cpp` yarım kalan ağ kuruluşunda alınan iki görüntüyü serbest bırakıyor. Hata döndüren sürücünün çıktısına sahiplik atamıyor. `vram220.py` önce 2.400, sonra 0 sızıntılı deneme, 2.700 hata ve 100 başarılı yenileme. | Sürücü işlevleri taklit edildi. Uzun oyun oturumunda VRAM seyri ölçülmeli. |
| 6 | Kurulum ve kaldırma | x64 motor seçimi ve isteğe bağlı dosyalar aynı geri alma kapsamında. Bağlantılı hedef, kullanıcı dosyası, özet, x86 INI ve eksik kayıt korumaları. `installer220.ps1` 20 kur-kaldır çevrimi ile sekiz ek grup. Eski geçiş testinde 13 kontrol. | Kaynak testleri küçük geçici dosyalar kullanıyor. Zorla süreç kapatma veya güç kaybı sonrası otomatik kurtarma garantisi yok. |
| 7 | Gecikme seçeneği | `Latency219.h` ortalama 12 ms altına inerken henüz tutmaya geçmeyen erken denemeyi de temizliyor. `latency220.cpp` 6.000 takılı denemeden sıfıra, 2.991.000 sanal kare. | Fiziksel giriş gecikmesi veya FPS kazancı ölçülmedi. |
| 8 | OpenFG | `pacing220.py` köprünün gerçek kararı ve OpenFG kuyruk denetimiyle 60 koşu, 252.000 girdi. 64 karede iki adet 299 µs boşluk tutmayı engelleyebiliyor. Sınırdaki 300 µs kontrolü farklı sonuç veriyor. | Mevcut kısa günlüklerde Black Flag ve BioShock XeFG kullanıyor. Canlı OpenFG oturumu gerekli. |
| 9 | OpenSR | `OpenSrFeature_Dx12.cpp` kaynak dikdörtgenlerini taşmaya karşı denetliyor. Büyütme hatasında daraltıp kırpma yerine sınırlı yeniden deneme ve gerektiğinde FSR dönüşü var. Eski bağlam, doğrulanmış kuyrukta GPU işareti tamamlanana kadar tutuluyor. `opensr220.py` 100.000 boyut değişimi. | Doğrulanmış kuyruk yoksa uyarı ve eski bekleme aralığı geçerli. Gerçek D3D12 ve dinamik çözünürlük geçişi açık. |
| 10 | Odaklı NR geçişi | İsteğe bağlı `MochizukiNrHoldGridTyped` dışa aktarımı BGRA ile RGBA hedefini ayırıyor. Bütçe ve ayrı kuyruk koşulları korunuyor. `foveation210.py` 100 BGRA geçişinde 7.100 ve 900 eski senaryoda 135.450 güncel kareyi korudu. | Denetimli ağ hazırlayıcıyla karar testi. Her çözünürlük değişimini kapsamıyor. |
| 11 | Model önbelleği ve onarım | `ONAR.ps1` bilinen iki OPTIMIZED önbelleğini inceliyor. Bozuk kopya ayrılıyor. Sağlam, okunamayan veya başka dosyalara dokunulmuyor. | Yeniden oluşturma ve hız için gerçek aygıt gerekiyor. |
| 12 | Menü ve takılma | Menüde üç dosya sorgusu iş parçacığı başına saniyede bir. `startup220.py` on sanal saniye ve 600 çizimde 1.800 yerine 30 sorgu. OpenSR kurulum ve büyütme süreleri kayıtta. | Disk sorgusu sayısı kare süresine çevrilemez. |
| 13 | Görüntü ve varsayılanlar | `visual220.py` 2.1.19'daki 279 dosyayı tam olarak sabitliyor. Sade, ton ve renk, görüntü koruması, hareket, FG, yapılandırma ve ağ listesi dahil. Geçmiş zamanlama denetimleri geri yama ile çalışıyor. | Standart Small için Sade 3,00 kask arkası ton farkı derinliksiz 2,039, derinlikle 1,895, Silver sınırı 1,351. [Önceki ölçüm](../2.1.19/mochi/SONUC.md) OPTIMIZED hakkında sonuç vermiyor. |
| 14 | Uzun dayanıklılık | `soak220.cpp` iki saatlik sanal zaman, 864.000 dönem, 500 NR ve 200 FG bayrak değişimi, 100 boyut ve 100 dönüş olayı, 1.000 yapay kesinti, 2.052 geçersiz referans reddi. Ardından 1.080.000 denetleyici adımı ve 300 zaman aşımı. | Bu bir CPU tekrarı. Gerçek GPU, pencere geçişi ve iki saatlik fiziksel oyun testi ayrı. |

## Kaynak oturumları

Önceki 19 dosya son test sürümünden, bazı dosyalarda birden fazla oturum bulunuyor. Ham günlükler depoya eklenmedi. Sürüm dizgesi yerine derleme kimliğine göre ayır. Aynı Silver adı farklı ağ nesillerinde kullanıldığı için önceki hızlı ağın referansı `b6de8325`. Standart ağla ölçülen yüzdeyi kişisel kazanım olarak kullanma.

- Black Flag `ff4fe47` için 23:04:54 ile 23:05:09 arasında yazılan iki 15 saniyelik özette birleşik GPU süresi 9,903 ms (913 örnek) ve 16,485 ms (762 örnek). İkinci pencerede 752 bekleme örneği ortalama 2,515 ms. İlkinde kayıtlı bekleme örneği yok. Bunlar üst üste binebilir. CPU kayıt süresi iki pencerede de 0,018 ms. XeFG son kez 23:03:48'de 2× oldu. Menü 23:04:06'da kapandı ve 23:05:14'te açıldı. Bu sırada ağ kurma kaydı yok. Üç 3.600 karelik özette tutma sıfır.
- World at War için 23:15 ve 23:18 açılışlarında Silver OPTIMIZED hazırlığı yaklaşık bir saniye, iki kayıtta da 34 isabet ve sıfır yeniden derleme. 600–1.200 arası kaynak hızı 56,88 ve 69,35 FPS. 1.200–1.800 arasında 69,80 ve 69,78 FPS. Menünün kullanımı farklı. Soğuk hazırlık ile kalıcı yavaşlama ayrı incelenmeli.
- F5 matematiğinin ağır yapay örneklerinde hem giriş hem dönüş ayrı kesme üretti. Eski koruma doğrusal parlaklık perdesinde 85/100, diğer dört grupta 0/400 kez müdahale etti. Karar iki kez tüketilmedi. Bu oran gerçek sahnelerin veya FidelityFX'in başarı oranı değildir.

## Yeniden ölçüm

Normal çalışmada ek tanılama kapalı. İşlemi başlatmadan önce ortamda `LEMMY_220_TRACE=1` kısa olay özetlerini açar. `2` ayrıca uygun ve hizalanmış SDR karelerinde mevcut renk ölçerini sıklaştırır. Yalnız görüntü incelemesine uygundur. Performans karşılaştırması için düzey 2 kullanma. Ortam değişkenini kaldırıp uygulamayı yeniden başlatmak eski ölçüm sıklığını geri getirir. Ek görüntü dosyası oluşturulmaz.

```text
python tools/incele220.py --self-test
python tools/incele220.py OptiScaler.log dx9-host.log mochizuki_nr.log --start 23:04:54 --end 23:05:09
```

Saatler pencerenin yazıldığı zamanı gösteriyor. Dosyalar otomatik birleştirilmez. Aynı saatte farklı oyun kayıtları olabilir. İlk ve sekizinci kareden sonra 64'lük pencereler var. Kapanışta dolmayan son pencere eksik kalabilir. Her üç karakterde ilk iki hane bayraklar, son harf işlemin sonucu. Bitler sırasıyla hareket geçerli, kesme, hareketin geri gelişi, ızgara, NR açılışı, F5, odaklı NR ve FG rehberi. N güncel çıktı, R kayıt alınamadı, C tüketici reddetti, U güncellik doğrulanamadı, G kayıt istenmedi. U her zaman hata anlamına gelmez. Önceki kareden okunan kesme ile GPU ortalaması tek karelik nedensellik kanıtı vermez.

Gerçek oyunda öncelik aynı kayıttan iki açılış ve aynı kamerada efekt öncesi, sırası ve dönüşü. Kontrol olarak gerçek sahne kesmesi de gerekiyor. Kaynak FPS, kare süresinin %99'luk dilimi, NR çıkışı, VRAM ve etkin model ayrı tutulmalı. XeFG ve OpenFG aynı sahne, çarpan ve hız sınırıyla karşılaştırılmalı. Yeni görsel yöntem eklenmedi.

## İkinci tur ölçümleri ve son denetimler

İlk denetim [51902435793](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51902435793) başlangıç kaydını sınadı. [51904511830](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51904511830) tam değişikliklerle Windows derlemesi, x86 köprü, yedi çalışma zamanı giriş noktası, Windows PowerShell 5.1 üzerinde 20 kurulum çevrimi, eski sürüm geçişleri ve yazılımsal Vulkan efekt aşamasını geçti. Linux'ta PowerShell 7 ile ayrıca 30 çevrim geçti. Bu turda eski sürümü sınayan negatif kontrol zaman aşımına uğradı. Sonraki denetimde yalnızca eski `e1430906` kaydındaki 4 iş parçacıklı isim tablosu yarışı için zaman aşımı eski sürümün başarısızlığı olarak raporlanır. Adayda aynı süre aşımı testi durdurur. Üç deneme, 120 saniye sınırı ve eski sürümde en az 15 hatanın gösterilmesi koşulu değişmedi.

Yazılımsal Vulkan'da 640×360, 4 normal + 2 efektli + 6 temiz kare. Tabloda temiz kamera dizisiyle ortalama mutlak RGB farkı var. Her satırda ilk iki temiz kare gösteriliyor. Ağın yerini test işlevi alıyor. Oyun kaydı, gerçek ağırlıklar ve F5 kararı bu teste dahil değil.

| Sade | Efekt | Hareket korundu | Hareket iki kare kayıp |
|---|---|---|---|
| 2,00 | Bulanıklık | 3,923 → 0,384 | 0,024 → 0,002 |
| 2,00 | Kızarma | 3,241 → 0,068 | 0,024 → 0,002 |
| 2,00 | Patlama | 3,241 → 0,068 | 0,024 → 0,002 |
| 3,00 | Bulanıklık | 4,388 → 0,055 | 0,028 → 0,001 |
| 3,00 | Kızarma | 3,655 → 0,062 | 0,028 → 0,001 |
| 3,00 | Patlama | 3,655 → 0,062 | 0,028 → 0,001 |

Tüm denemelerde ikinci temiz kareden itibaren sapma bir RGB kodunun altında kaldı. İlk temiz karedeki farkın iz olarak görülüp görülmediğini bu ölçüm tek başına göstermez. Hareket kaybolunca uygulanan uzamsal yolun etkisi bu tablodan çıkarılamaz.

Son kayıt düzeltmesi boyut veya kare sırası değiştiğinde bir önceki pencereyi kendi son sıra numarasıyla kapatıyor. Günlük okuyucusu kesmede güncel, doğrulanamayan ve eksik çıktıları ayırıyor. Kaydın sabit pencereleri, gecikme denetleyicisinin her adımda güncellenen 64 karelik penceresiyle birebir örtüşmeyebilir. 256 bayrak birleşimi ayrıca sınanıyor.
