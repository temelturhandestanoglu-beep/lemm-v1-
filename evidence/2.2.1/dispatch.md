# 2.2.1 · Son görüntüden AMD MFG hazırlama ve üretim

2.2'de FSRFG geri çağrısı, yükseltici bulunmadığında yalnız OpenFG için son görüntü kılavuzlarına izin veriyordu. Bu yüzden hazır hareket ve derinlik kaynakları bile tek başına AMD kare üretimini başlatamıyordu.

## Kareyi kabul etme koşulları

Her iki DXGI oluşturma yolunda da özel AMD sağlayıcısı bağlanamazsa son görüntü isteği `false` döndürür. Bu yolda standart FSR bağlamı oluşturulmaz. Sağlayıcı bağlandıktan sonra `EvaluateState` artık standart FFX modülünün hazır olmasını beklemez.

Kaynak kareyi hazırlarken `Dispatch`, iki kılavuzun da o kare için kabul edildiğini doğrular. Duraklama sonrası doğrudan güncel yuva seçilir. `FinalInputs221` kaynakların ayrı olduğunu, kare numarasını, ekran boyutunu ve RG16F hareket ile R32F derinlik biçimlerini denetler. Süre için kaynak kare aralığı kullanılır. Bu yolda hareket çevirme, asenkron çalışma ve yeniden izdüşüm kapalıdır.

Optik akış ekranın tamamını kapsadığı için özel AMD son görüntü yolunda üretim alanı sol üst köşeden başlar ve kılavuzlarla aynı boyuttadır. Bu yol eski INI alan ayarlarını yok sayar. Oyunun yükseltici kullandığı yolda elle belirlenmiş alan ve otomatik ortalama korunur.

FFX hazırlaması ve komut listesinin kapatılması başarılı olduktan sonra liste kuyruğa gönderilir. Ardından `PreparedFrames221` kare numarasını, giriş türünü ve geçmiş sıfırlama kararını saklar. Bir yuva yeniden kullanılırsa veya bağlam kapanırsa eski hazırlama sonucu o yuvaya yazılamaz. Kaynaklar bırakıldığında, özellik kapatıldığında ve bağlam kurulurken bekleyen kayıtlar silinir.

Geri çağrı tam kare numarasını bir kez tüketir. Geciken çağrı yeni karenin kılavuz bayrağını kullanmaz. Eksik kayıt, tekrar, sıra gerilemesi, sahip değişimi, kapanış veya geçersiz çıktı durumunda üretilen kare sayısı sıfırlanır. Oyun yükseltici kullanmaya başlarsa normal yükseltici kontrolleri korunur. İlk gerçek kare henüz yokken üretim yapılmaz.

## Boyut değişikliği ve kapanış

FG kapalıyken ekran küçülürse değişim bayrakları sonraki geçerli kareden önce temizlenebiliyordu. Artık AMD son görüntü yolunda ilk geçerli çiftin boyutu açık bağlamın boyutuyla iki eksende karşılaştırılır. Fark varsa önce eski bağlam kapatılır. İki DXGI oluşturma yolu da özel sağlayıcının önceki zinciri veya FG bağlamı hâlâ açıksa yeni bir bağlamla üzerine yazmayı reddeder.

Kapatma başarısız olursa nesneler korunur ve üretim devre dışı kalır. FG açıkken on kaynak kare geçtikten sonra bir kez daha kapanış denenir. Tekrar başarısız olursa aynı aralık korunur. Başarılı kapanıştan sonra yeni bağlam normal on karelik ısınma sürecinden geçer. Kararlı karelere yeni bir bekleme çağrısı eklenmedi. Kapanış anında sağlayıcının kendi bekleme süresi geçerlidir.

## CPU doğrulaması

İlk denetim 2.2 kaynaklarında AMD son görüntü bağlantısını bulamadı. Yeni `tests/lemmylevni2/finaldispatch221.py` üretim kodundan giriş denetimini, yuva yönetimini, geri çağrının ilgili bölümlerini ve sağlayıcıya gönderimi alıp C++20 ile derler. Aygıt ve sağlayıcı taklit edilir. Linux üzerinde GCC, ASan ve UBSan ile aşağıdaki denetimler geçti.

| Denetim | Sonuç |
|---|---|
| Geçerli ve hatalı kılavuzlar | 100.000 kabul, 1.200.000 ret |
| Gecikme, tekrar, giriş geçişi ve sağlayıcı hatası | 10.000 döngü |
| 22 iptal koşulu | 220.000 iptal, aynı sayıda başarısız yeniden deneme |
| Negatif, sıfır ve ekranı aşan INI alanları | Son görüntüde tam ekran, normal yolda elle belirlenmiş değerler veya otomatik ortalama |
| FG kapalıyken 1080p'den 720p'ye geçiş, duraklarken genişlik artışı | Eski boyutla üretim yapılmadı |
| Üst üste iki kapanış hatası | FG kapalı 50 değerlendirmede tekrar yok. Açıldıktan sonra iki on karelik aralık ve normal ısınma doğrulandı |
| Kararlı boyut ve zincir oluşturma | 100.000 karede ek kapatma veya açma yok. İki DXGI yolunda 16'şar durum geçti |
| `cadence22.py` ile uyumluluk | 1 milyon AMD kuyruk işlemi, 2.000 yeniden boyutlandırma, 42 bellek ayırma hatası, XeFG ve OpenFG denetimleri geçti |

```bash
python3 -I -B tests/lemmylevni2/finaldispatch221.py
AMD22_SRC=../amd221 python3 -I -B tests/lemmylevni2/cadence22.py
```

İkinci komut, uyarlanmış AMD sağlayıcısının kaynak dizinini kullanır. Bunlar CPU testleridir. DX12 komutlarının GPU'da tamamlandığını, sentetik derinliğin görüntü kalitesini, gerçek kare çarpanını ve sunum aralıklarını doğrulamaz. Bunlar için oyunda ölçüm gerekir.

## Uzun toparlanma deneyi

Aynı başlatma, değerlendirme ve bekleme koduyla sahte DX12 aygıtında 32.768 rastgele boyut ve açma/kapama döngüsü çalıştırıldı. Eski bağlamın bırakılması her döngüde en fazla üç kez başarısız olabiliyor. Her geçişten sonra 64 adımda, toplam 2.097.152 adım boyunca, kullanımdayken silinen kaynak, boyutu yanlış etkin bağlam ve tekrarlanan kurulum denetlendi. Her dizinin sonunda doğru boyut etkin, bekleyen eski bağlam yoktu.
