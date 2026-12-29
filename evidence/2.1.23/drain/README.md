# Kuyruk boşaltma ve hatalı bekleme

**KALDI** · `WaitForSingleObject` başarısızlığı, bekleme süresi dolmadan da zaman aşımı olarak bildiriliyor. **GEÇTİ** · Kuyruk durduğunda kaynakların erken bırakılmaması ve yalnız laboratuvarda hata kodunun ayrılması. Gerçek Windows ve Black Flag oturumu **ÖLÇÜLMEDİ**.

[Deney](../../../tests/lab222/drain223.py) · [GCC](gcc.txt) · [Clang](clang.txt) · [Kaynak özetleri](sources.txt) · [Bellek baskısı](../BUTCE.md)

## Hangi durumda?

Bellek baskısı deneyinde doğrudan yeni boyutu isteyen yol iki defa `Drain` çağırmıştı. Bu ek test bir boşaltmanın altındaki kararları inceler. [Ürün kaynağında](../../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp#L2803) `DrainD3D12`, `WAIT_OBJECT_0` dışındaki her sonucu `HRESULT_FROM_WIN32(ERROR_TIMEOUT)` olarak döndürüyor. `Drain` bunu aygıt kaybı sayıyor. Bu nedenle gerçek bir bekleme hatasında ilk neden kayboluyor. Belirli bir oyunda bu hatanın oluştuğuna veya aygıtın gerçekten kaybolduğuna ilişkin veri yok.

2.1.21, 2.1.22 ve `a3450277` kaynaklarında karşılaştırılan işlev grupları aynı. İki son kaydın tüm çalışma zamanı kaynak dosyası da aynı. C++ sınaması bu ortak dosyadan derlendi. 2.1.21 ile karşılaştırma kaynak düzeyinde.

| İkinci kuyrukta bekleme | Beklenen HRESULT | Ürün | Yalnız teşhis deneyi |
|---|---|---|---|
| Süre doldu | 800705b4 | 800705b4 | 800705b4 |
| API hatası, geçersiz tanıtıcı | 80070006 | 800705b4 | 80070006 |
| API hatası, hata kodu sunulmadı | 8007001f | 800705b4 | 8007001f |

Her kolda 23 senaryo çalıştı. Süre dolması ve iki hata girdisi normal çalışma ve çıkış bayrağı için tekrarlandı. Orijinal kolda dört yanlış HRESULT ile çıkış 1, yalnız teşhis kolunda sıfır yanlışla çıkış 0. Her iki derleyicide sonuç aynı. Deney kolu olay kapatılmadan önce `GetLastError` okur. Hata kodu sağlanmazsa genel hata kullanır. Bilinmeyen tamamlanmayı hiçbir durumda başarı olarak kabul etmez. Terminal aygıt kaybı sınıflandırması, erken çıkış ve kaynak koruması değişmedi. Bu varyant testin geçici C++ kodundadır. Windows ve gerçek kuyruk ömrü sınanmadığından ürüne eklenmedi.

## Bekleme ve sahiplik

* Hiçbir kuyruk hatasında yedi bekleyen kaynak erken bırakılmadı. İki üretici kuyruğundaki sayılı referanslar hata sonrasında toplam altı, başarılı boşaltmadan sonra iki dış sahip düzeyindeydi. Geçici olay ve çit kalmadı. Çit veya olay oluşturma, kuyruk sinyali, olay kaydı, Vulkan zaman çizgisi ve Vulkan çit bekleme hataları ayrı denendi. Zaman çizgisi başarısızsa çitlere ilerlenmedi. Başarısız boşaltmada komut yuvaları sıfırlanmadı.
* Üç oyun kuyruğu sıra ile bekleniyor. Normal çalışmada her bekleme çağrısının parametresi 30.000 ms, çıkış bayrağında 2.000 ms. Ardından Vulkan zaman çizgisi ve bekleyen üç çit için ayrı ayrı 2.000 ms sınırı var. Bunlar çağrı parametreleri. Geçen oyun süresini göstermezler.
* Ayrı bir senaryoda ikinci kuyrukta denetimli duraklatma sırasında çağıran iş parçacığı dönmedi, Vulkan tarafına geçilmedi, kaynaklar tutuldu. Karşı iş parçacığının 25 ms hedefli duraklatması özgün kolda GCC ile 25.090 µs ve Clang ile 25.093 µs ölçüldü. Teşhis kolunda aynı sırayla 25.107 ve 25.078 µs. Buradan 67 eksik çağrının kaç milisaniye sürdüğü çıkarılamaz.

## Tekrar

Debian 13 x64, Python 3.12.14, C++20, GCC 14.2 ve Clang 19.1.7, -O2, ASan ve UBSan. İlk Clang çağrısında derleyici PATH içinde yoktu. Yerel araç dizini eklendikten sonra tüm deney tekrarlandı. Her komut önce değişmemiş [memory213](../../../tests/lemmylevni2/memory213.py) temelini GCC ile çalıştırır. Sonra bu düzenekteki kaynakları sayan yapıya gerçek `DrainD3D12`, `DrainGameQueues`, `ForgetProducers`, `VulkanIdle`, `WaitInFlight`, `FramesDone`, üretici ve hata sınıflandırma kodları eklenir. Win32 olayları, COM ve Vulkan dönüşleri benzetimdir. Çıkış bayrağı tüm oturum yıkıcısını çalıştırmaz. Rastgele tohum, görüntü veya model yok. Test betiği ancak hem özgün hatayı hem teşhiste beklenen ayrımı görürse sıfır döndürür.

```sh
CXX=g++ python3 -IB tests/lab222/drain223.py
CXX=clang++ python3 -IB tests/lab222/drain223.py
```
