# Cronos ve aynı boyutta değişen DXGI 10 / 26 renk tamponları

[2.1.15 oyun raporu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ana/evidence/2.1.15/oyun-analizi/README.md) yaklaşık on dakikada 29 biçim değişimi ve 61 yavaş NR kayıt çağrısı bildiriyor. Kayıtta ölçülen 6–8,5 ms tahsis maliyetinin ne kadarının giderildiğini henüz bilmiyoruz.

## Uygulama

[MochizukiNrRuntime.cpp](../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp) aynı doğrusal RGBA16F ağını kullanan R16G16B16A16_FLOAT ile R11G11B10_FLOAT arasında geçişte, önceki biçimin tamamlanmış tamponlarını tek bir yedek sette tutabiliyor. İlk geçişte diğer biçimin seti normal yoldan oluşturuluyor. Sonraki geçişler yalnız eşleşen ve kullanılmayan bir set varsa bu tahsisten kurtuluyor.

- [MochizukiBackend.cpp](../../OptiScaler/dlssnr/backend/MochizukiBackend.cpp) RenoDX'i seçiyor. Bu yolda NR'ye derinlik kopyalanmıyor. FSR'a sunulan kendi derinlik girdisi korunuyor. Otomatik dinamik çözünürlükte hem tam giriş hem aynı kapasitedeki alt dikdörtgen destekleniyor. Hareket, boyut, kapasite, ek geçiş veya sonuç dokusu tanımı uyuşmazsa yedek set kullanılmıyor.
- Tek üretici kuyruğu, gönderilmiş ve doğru nesil için emekliye ayrılmış iş gerekiyor. İptal edilen, gönderimi belirsiz ve sahipsiz listeye ait kaynaklar kapsam dışında kalıyor. Set ancak sonraki D3D12 üretici sinyali ve Vulkan bitiş değeri birlikte doğrulanınca saklanıyor. Erken geri dönüşte bekleme eklenmiyor. Normal tahsis ve mevcut güvenlik kontrolleri çalışıyor.
- Yeni kare kendi renk ve hareketini yüklüyor. Vulkan yüklemesi görüntüyü UNDEFINED durumundan başlatıyor. D3D12 sonuç dokusu kopyadan sonra NON_PIXEL_SHADER_RESOURCE, çıkış tamponu COMMON durumuna dönüyor. FFX ve FSR31 ikame dokusuna oyunun kendi renk geçişini uygulamıyor. Ağ geçmişi ve hazır kareler yedek sete taşınmıyor.
- Ek setteki tahmini bellek sınırı 200 MiB. 2560×1440 iç çözünürlük ve DXGI 26 için 196,875 MiB gerekiyor. Doğrudan 3840×2160 giriş bu sınırı aşıyor. Ölçülemeyen ya da sıfır kullanımda ve normal %90 bütçe sınırına 512 MiB'den az kaldığında set tutulmuyor. Kullanılmadan 60 saniye dolduğunda ilk uygun karede, ağ değişiminde, tam boşaltmada veya bellek baskısında bırakılıyor. Bütçe saklarken, geri alırken ve yedek beklerken saniyede bir denetleniyor.
- Günlükte `float buffer reuse` satırı toplam isabet sayısını ilk dört kullanımda ve sonrasında ikinin kuvvetlerinde bildiriyor. Uygulama yeni GPU kuyruğu veya bekleme eklemiyor. Gecikme, VSync, FPS ve kare çarpanı ayarlarına dokunmuyor.

### Gönderim aksarsa

- Geri alınmış set ilk defa kullanılırken aynı D3D12 komut listesi geçerli oyun görüntüsünü çıkış tamponuna da kopyalar. Böylece hem NR kaydı hem de Vulkan üzerinden yedek kopya başarısız olursa önceki biçim geçişinden kalmış görüntü okunmaz. Bu ek kopya ilk başarılı gönderimle sona erer. Sürekli aynı biçimde çalışırken tekrarlanmaz. Maliyeti fiziksel kartta ölçülmedi.
- Çalışma motoru üretici kuyruğunu Vulkan komutlarını kaydetmeye başlamadan önce izlemeye alır. Kuyruk listesi için bellek ayrılamazsa kuyruk kapanışa kadar tutulur ve oturum yeni kare kabul etmez. Kuyruklar arası mevcut bekleme mantığı değişmedi.
- Gönderim girişimi ve başarılı gönderim ayrı izlenir. Yalnızca o işin ağı veya yedek kopyası gönderildiyse emeklilik geçerli sayılır. İptal edilen kayıtlar mevcut iptal yolunu kullanır.
- Tüketici listesi gönderildiği hâlde aradaki çağrı hiç yapılmazsa ağın tamamlandığını gösteren sinyal yoktur. 2.1.16 ile gelen çalışma motorunda `MochizukiNrRetireOnQueue` kapanış için komut listesini alan gerçek kuyruğu kaydeder. Bu işlem v1 tablosunun boyutunu değiştirmez. Eski bir çalışma motoru yüklenirse yalnız kendi `Retire` işlevi kullanılabilir.
- Geri alınan sete ilk yazı kaydedildikten sonra komut listesi bölünemezse oyun o listeyi daha sonra çalıştırabilir. Sonraki kare aynı boyutta bile olsa bu set ayrılır. Eksik çağrı ve bu iptal ortak bir sınır kullanır. İlk olayda ilgili D3D12 başvuruları oturum kapanana kadar korunur, bu set kullanımdan çıkar ve yeni tamponlarla devam edilebilir. Aynı oturumda ikinci olayda sınırsız bellek birikmesini önlemek için NR yeni kare kabul etmez. Oturumun yeniden başlatılması gerekir.

## Doğrulama

Linux'ta `python3 -B tests/lemmylevni2/cronos216.py` ile üretim kodundaki geometri, emeklilik, iki tamamlanma denetimi, bellek tahmini ve set devri çalıştırıldı. D3D12 ve Vulkan sürücüleri yerine sayaçlı nesneler ile denetimli sinyaller kullanıldı. 29 geçişlik senaryo 20 saniye aralıklı sentetik bir dizidir. Gerçek oturumun ham kareleri veya zaman çizelgesi depoda yok.

Ek hata testlerinde iki üretici kuyruğu için normal sonuç, yedek kopya ve iki kaydın birlikte başarısız olması sınandı. Ayrıca geri alınan çıkışa geç yazının yeni kareyi etkilemediği ve eksik çağrıda ikinci kuyruğun referansının bellek hatasında dahi korunduğu doğrulandı. Gerçek `CopyToBuffer`, `RecordInputs`, `EnqueueNetwork`, kuyruk kaydı ve `Retire` kodu çalıştı. Vulkan gönderimi ve sürücü kopyaları benzetildi. Geç gelen emeklilik, kuyruk listesi tahsis hatası ve tekrarlayan eksik çağrı denetimleri de geçti. `memory213.py` yeni eksik çağrı vakası ile önceki 100.000 nesil denetimini geçti.

| Senaryo | Oluşturulan set | Yeniden kullanım |
|---|---:|---:|
| 1708×960, 29 değişim, bütçe bilinmiyor | 30 | 0 |
| 1708×960, 29 değişim, yeterli bütçe | 2 | 28 |
| 2560×1440 tam giriş, otomatik çözünürlük, 29 değişim | 2 | 28 |
| 2560×1440 içindeki 1708×960 alan, otomatik çözünürlük, 29 değişim | 2 | 28 |
| 1708×960, 100.000 değişim, zamanında tamamlanma | 2 | 99.999 |

Ek karışık yük sınamasında 500 sanal oturumda 1.000.000 biçim geçişi çalıştı. 43.756 boyut değişimi, 145.282 düşük veya bilinmeyen bütçe durumu ve 333.335 doğal 4K giriş vardı. Koşullar çakışabilir. Bağımsız beklenen sonuçla her geçişte karşılaştırıldığında 364.412 yeniden kullanım ve 635.588 normal tahsis görüldü. Tam boşaltma eklenmedi. Her kapanışta kaynak referansları sıfıra indi. Dağılım sınır koşullarını zorlamak için seçildi, Cronos'taki beklenen isabet yüzdesini vermez.

1708×960 için yedek set tahmini biçime göre 79,27 veya 87,57 MiB. Sürücüde ölçülen kullanım farklı olabilir. Testler gecikmiş veya geçersiz sinyal, cihaz kaybı, iki kuyruk, iptal, zaman aşımı, düşük bellek, eşleşmeyen doku, kapanış ve tam 4K girdide kapsam dışına çıkmayı da kontrol ediyor. Ek olarak `memory213.py`, `vram212.py`, `foveation210.py` ve `model211.py` geçti. Yerel ortamda LeakSanitizer çalışmadığından yalnız yerel denemede `ASAN_OPTIONS=detect_leaks=0` kullanıldı. Yeni testte her kaynağın referans sayısı ayrıca denetlendi.

Fiziksel ekran kartında yeni sürümle Cronos çalıştırılmadı. Bu sayılar oyun içi isabet oranını, takılma sayısını, FPS'yi veya gecikmeyi göstermiyor. Değişimler 60 saniyeden uzun aralıklarla gerçekleşirse, ek kuyruk kullanılırsa ya da biçimle birlikte diğer özellikler de değişirse gerçek kazanç düşer.
