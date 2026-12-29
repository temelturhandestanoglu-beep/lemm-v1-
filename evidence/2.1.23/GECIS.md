# Odaklı NR geçişi

**KALDI** · 2.1.22'nin doğrudan yeni boyutu isteyen yolunda yapay işçi çalışırken sonuç yok. Aynı boyutlar için Present yolunun önceki ızgarada güncel kareyi sürdürdüğü doğrulandı. Gerçek Black Flag Resynced oturumu **ÖLÇÜLMEDİ**.

[Kayıt](grid223.log) · [Test](../../tests/lab222/grid223.py) · [Özgün düzenek](../../tests/lemmylevni2/foveation210.py)

`python3 tests/lab222/grid223.py` önce değişmemiş 2.1.22 testini koşturur. İkinci yürütmede aynı üretim kararlarını, uyumsuz boyutu da benzetebilen aktarım ve işçiyle sınar. G++ C++20, -O2, ASan ve UBSan. Bir doğrulama düşerse işlem sıfırdan farklı döner.

## Ne yeniden üretildi?

İş emrindeki 2128×1200 giriş için hafif ön ayarın hesapladığı çalışma boyutu 1856×1152. Deneyde RGBA8 ile RG16F, hizalı hareket, derinliksiz giriş ve ayrı derleme kuyruğu kullanıldı. Bunlar [eski bir Black Flag kaydının](../2.1.17/ac-lock.md) biçimlerine dayalı laboratuvar girdileridir. 29 Aralık oturumunun biçimlerini veya kullanılan ağını kanıtlamaz.

| Derleyiciye ayrılan çağrı sayısı | Doğrudan girişte sonuçsuz | Present yolunda sonuçsuz | Yeni ağın ilk kaynak kimliği |
|---:|---:|---:|---:|
| 1 | 1 | 0 | 2 |
| 66 | 66 | 0 | 67 |
| 67 | 67 | 0 | 68 |
| 68 | 68 | 0 | 69 |
| 134 | 134 | 0 | 135 |

DRS kapalı ve otomatik için aynı tablo elde edildi. 67 çağrı **deney girdisi**. Her birinde doğrudan istekte etkin ağın boş olduğu ölçüldü. Present yolunda ise daha önce işlenmiş resim tekrarlanmadan her çağrıda girdi ve kaynak kimlikleri eşleşti. D3D12 komutları, oyun, model ve gerçek derleme çalışmadı. 1391 ms ve OpenSR'ın sürmesi aktarılan gözlemler. Gerçek bekleme, gösterim aralığı ve tepe VRAM ölçülmedi. Bu gözlemden tam oyun donması çıkarılamaz.

## Kaynak ve güvenlik koşulları

* [AmdBridge](../../OptiScaler/dlssnr/amd/AmdBridge.cpp#L1273) yükseltme öncesi çalışma boyutunu değiştirip warp sonucunu Record'a verir. [Serves](../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp#L4464) aynı boyut ve biçimi ister. [EnsureNetwork](../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp#L4613) bu durumda eski tamponları emekliye ayırır. Kuyruklar ayrı ve bütçe yeterli olsa bile uyumsuz ağ TakeNetwork ile işçiye devredilir. Yeni ağ hazır olmadan sonuç üretilemez.
* [Present](../../OptiScaler/dlssnr/amd/PresentExperimental.h#L1322) yeni boyutu önce sorar. [SelectGrid](../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp#L4781) tam eşleşme, bilinen bütçe ve ayrı kuyrukla hazırlığa izin verir. İptal, A→B→A, bilinmeyen ve yetersiz bütçe, tek kuyruk, iş parçacığı başlatma ve derleme hatası, bellek yetersizliği ayrı sınandı. Aygıt kaybı hata yoluna girdi. Abandon için denetimli tamamlama ve zaman aşımında sahiplik devri sınandı. Gerçek cihaz sıfırlama, GPU kaynak ömrü ve kapanış süresi açık.
* [HoldPresentGrid](../../OptiScaler/dlssnr/backend/MochizukiBackend.cpp#L324) kendi komut listelerini kullanmayan köprüde hazırlık başlatmıyor. [PrepareGrid](../../OptiScaler/dlssnr/amd/Foveation.h#L363) Present çitini varsayıyor. Yükseltme öncesinde henüz gönderilmemiş oyun listeleri olabiliyor. Bu iki çağrıyı doğrudan taşımak eski dokuyu geçersiz kılabilir. 29 Aralık çağrılarının biçimi, etkin alanı, kılavuzları, kuyruk sahipliği ve iki ağın aynı anda sığdığı doğrulanmadığından bu deney ürün koduna alınmadı.
