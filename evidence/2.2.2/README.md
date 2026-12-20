# Lemmylevni 2.2.2

Temel sürüm [2.2.1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/f17dd898831cc2cecc59f5cb239c76c3a0a3420b). Bu sürüm Cronos profilindeki seçim engelini ve gereksiz işlem tekrarlarını ele alıyor. Kullanılan oyun profilleri sentetik test girdileriyle temsil edildi. Kişisel günlükler pakete veya kaynak ağacına eklenmedi.

## Değişiklikler ve denetimler

| Konu | Davranış | Denetim |
|---|---|---|
| Cronos ve AMD MFG | DX12’de AMD açıkça seçilip kaydedilince giriş Upscaler ve kare üretimi açık olarak kaydedilir. Vazgeçme önceki girişi korur. Özel AMD sağlayıcısı standart FSR FG hazırlığından bağımsız denenir. | cronos222, menu221, provider221 |
| F5 başlangıcı | F5 seçiliyse hazırlık arka planda başlar. Geçişte çalışan FidelityFX sürer. Soğuk başlangıçta hazırlık süresince geçersiz hareket temizlenir. | f5perf222, warm217 |
| NR beklemeleri | Aynı kuyruğu iki defa bekleme kaldırıldı. Tamamlanmış Vulkan işi durum sorgusuyla geçilir. Bekleyen iş ve hata yolları korunur. | nrperf222, nr_fence |
| XeFG çarpanı | Sabit çarpan değişiminde sağlayıcının kabulü beklenir. Menünün fazladan kapatıp açması kaldırıldı. | xeswitch222, xefg_rejection |
| F5 kare maliyeti | Hareket alanının tamamı yazılıyorsa önceki temizleme atlanır. Geçersiz karede sıfırlama sürer. | f5perf222, tests/motion/f5_warp.py |
| NR geçmişi | Sadece bir sonraki hazırlığa kadar geçerli olan başarılı sıfırlama birleştirilir. Yeni kesimler ve hata sonrası tekrarlar korunur. | nrperf222, history217 |
| AMD MFG sayaçları | İstenen, sıraya giren ve DXGI tarafından kabul edilen kareler ile başarısız ve atlanan sunumlar ayrılır. | amdperf222, tools/amd-mfg/check_windows.py |
| Sürüm karşılaştırması | Aynı girdilerle iki sürümdeki gerçek kod bölümleri ayrı derlenir. | compare222, [ölçümler ve sınırlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/cd78fe0f451144da61d0c6a0559ebc48819ad0e5/evidence/2.2.2/performans.md) |

## Korunan davranış

XeFG çekirdeği, gecikme yönetimi, kare zamanlaması, model seçimi, 2,00 görüntü ayarları ve görüntü işleme programları değişmedi. pins221, 2.2.2 için gözden geçirilmiş satırları geçici Git dizininde geri alıp 2.2.1 OptiScaler ağacının tamamını ve daha eski 17 referansı karşılaştırır. smooth_lock ve baseline217 eski referansları da denetler.

## Cronos

Oyun içindeki yükselticiyi açıp oyunun kendi kare üretimini kapatın. **Insert → FG → AMD MFG** seçimini kaydedin ve oyunu tamamen yeniden başlatın. AMD MFG etkin görünmeli. Log açıksa LemmyAMD222 satırlarındaki first_ok ve extra_ok değerleri, ara karelerin sunum API’sinden başarılı dönüş aldığını gösterir. Tek başına seçili çarpan veya sıraya alınan kare sayısı bunu doğrulamaz.

Fiziksel RX 9070 XT üzerinde Cronos oturumu, monitöre ulaşan kareler, gerçek FPS farkı, görüntü kalitesi ve giriş gecikmesi ölçülmedi. Yazılım testleri bu ölçümlerin yerini tutmaz.

## AMD MFG çıkışını doğrulama

Bir önceki profilde DLSSG girişi ve XeFG çıkışı seçiliyse **Mevcut ayarı veya paket varsayılanını koru** aynı yolu sürdürür. Cronos’ta yükselticiyi açık bırakın ve oyunun kendi kare üretimini kapatın. Kurucuda **AMD MFG (Windows 11, RX 9000, doğrudan DX12 ve oyun içi yükseltici)** seçeneğini kullanın. Ayarı değiştirince oyunu tekrar başlatın. Günlük açıksa `OptiScaler.log` içinde `LemmyAMD222` kayıtlarını oynanış sırasında birkaç aralık boyunca karşılaştırın.

- `first_ok` sıfırdan büyükse sunum API’si o aralıkta en az bir ilk ara kareyi kabul etti. Sabit 2× için `extra_ok=0` olağandır.
- Sabit 3× ve üzerinde ilk ara kareden sonraki başarılı ek sunumlar `extra_ok` sayacına girer. Sahne kesimlerinde veya hareket verisi eksikken her kare grubu seçilen çarpana ulaşmayabilir.
- İstek sayısı `gen_requested` ve kuyruğa eklenen `gen_queued` değerleri sunum kanıtı sayılmaz. `dispatch_failed` üretim isteğindeki başarısızlığı, `present_failed` sunum hatasını, `occluded` ise pencerenin görünmediği durumu ayırır.

## Cronos’ta NR açıkken kenar izi

Bu sürümün AMD MFG düzeltmesi kare üretim kaynağının seçilmesini ve kaydedilmesini kapsıyor. Kask ve gövde çevresinde görülen çizginin giderildiği henüz doğrulanmadı. 2.2.2, Hızlı 2 Geçiş 2,00 için kullanılan hareket örneklemesini ve geçmiş ağırlığını değiştirmiyor.

| Belirti | Yalnız oyun profili için tek değişkenli karşılaştırma |
|---|---|
| Hareket yönünün tersinde uzayıp duran kamerada kaybolan iz | **Zamansal → Geçmiş gücü** değerini deneme için 1,00’dan 0,50’ye çekin. Yalnız son karışımın ağırlığını azaltır. Titreşim artarsa ya da iz değişmezse 1,00’a dönün. |
| Kamera durduğunda kenarda kalan açık renkli şerit | NR panelinde **Parlak kenar halelerini azalt** seçeneğini açın. NR’nin eklediği parlaklığı hedefler ve ek bir GPU işlemi kullanır. Oyunun kendi konturuna ve koyu izlere etkisi sınırlıdır. |

Yalnız hareket sırasında oluşan iz için **Parlak kenar halelerini azalt** seçeneğini değiştirmeden başlayın. **Zamansal geçmiş** açık kalsın. Silver modelinin son karışımında geçmiş ağırlığı, ağın belirlediği güven katsayısı ile geçmiş gücünün ve 0,739746 katsayısının çarpımıdır. Aynı girdilerle 1,00 yerine 0,50 kullanıldığında bu adımın geçmiş ağırlığı yarıya iner. Kaynak formülünün 10.250 sayısal denemesi bu oranı doğruladı. Bu oran, oyunda görünür izin ne kadar azalacağını söylemez. FSR ve kare üretimi de sonuç üzerinde etkilidir.

Hızlı 2 Geçiş gücünü 2,00’da tutun. Bu değerde Hızlı 2 Geçiş’in ek derinlik koruması devreye girmiyor. Geçmiş gücünü karşılaştırırken kare üreticisini ve çarpanı aynı bırakın. Otomatik bir profil değişikliği yapılmadı.

Mevcut parlak kenar filtresi, WARP üzerinde iki kayan noktalı biçimin her birinde 48 tek piksellik yapay yay ile sınandı. Eklenen parlaklığın ortalama %5,74’ü kaldı. Her biçimde 24 kısa parıltı örneği de değişmeden geçti. Bu sayılar sentetik parlak kenarları tarif eder. Hareket izi, gerçek oyun görüntüsü ya da Radeon performansı için ölçüm değildir.

## Başlangıç ve performans

Yükselticisi olmayan oyunlarda hareket bilgisi son görüntüden hesaplanırken F5 seçilirse çalışan FidelityFX motoru hazırlık boyunca devam eder. Açılışta ikisi de hazır değilse ilk iki saniye içinde hareket verisi geçici olarak sıfırlanabilir. F5 hazırlığı daha uzun sürerse FidelityFX devreye girer. Cronos’ta oyun içi yükseltici açıkken bu yol kullanılmaz.

Aynı girdilerle yapılan sürüm karşılaştırmasında 188.416 geçerli F5 karesinde gereksiz temizleme kalktı. 98.304 tamamlanmış Vulkan işinde bekleme çağrısı kalktı. Her işte ayrıca durum sorgulandığı için toplam Vulkan çağrısı bu deneyde 131.072’den 155.648’e çıktı. Gerçek süre farkı sürücüye ve hazır iş oranına bağlı.


## Yayın ve doğrulama

## 21 Aralık 2026 · 2.2.2

[Lemmylevni-2.2.2-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.2.2/Lemmylevni-2.2.2-Tam-Kurulum.zip) · [Sürüm notları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.2.2) · [Sabit kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.2.2)

`lemmylevni-2.2.2` etiketi ve `kaynak/2.2.2` dalı [cd78fe0f451144da61d0c6a0559ebc48819ad0e5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/cd78fe0f451144da61d0c6a0559ebc48819ad0e5) kaydına bağlı. Geliştirme dalı `work/lemmylevni-2.2.2`.

[Derleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50683992581) · [Yayın](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50688632331) · [Son denetimler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/cd78fe0f451144da61d0c6a0559ebc48819ad0e5/evidence/2.2.2)

Paket 438.426.460 bayt. SHA-256 `d7c4da1f0bf88a97823becec6091086261553f017cd62739ed16178c7f31d2b2`

İçerik listesi SHA-256 `501c98a4b153e96b943dc11a78cf3d7b51e8940506a372c51f0d98573ba53dcc`. Yayımdan önce GitHub’a yüklenen tek ZIP tekrar indirildi ve oluşturulan dosyayla bayt bayt karşılaştırıldı. Yerelde Windows derlemesinden yeniden kurulan paketteki liste de aynı özeti verdi.

| Sınama | Sonuç |
|---|---|
| Seçim ve yeniden başlatma | Cronos yapılandırması, 24.576 vazgeçme ve 32 sağlayıcı durumu geçti. |
| Kurucu | Beş mevcut profilin kopyası ve bir 2,00 test profiliyle dört seçim, iki sistem dili ve ikinci uygulama sınandı. 48 karşılaştırmada ilgisiz ayarlar korundu. |
| AMD MFG | 16 milyon rastgele kuyruk işlemi, 32 bin boyut değişimi ve 42 bellek ayırma hatası. Sayaç sınamasında tur başına 121 bin benzetilmiş sunum grubu ve 200 bin eşzamanlı gönderim. |
| Cronos kaynak yönetimi | 16 farklı başlangıç değeriyle toplam 16 milyon sentetik geçiş. 4K, düşük bellek bütçesi, boyut değişimi ve kaynak bırakma dahil. |
| F5 | 32 ayar ve derinlik birleşimi, 5.100 iptal ve 7 hata yolu. Windows WARP’ta geçerli hareketin FP16 verisi doğrudan ve arka planda hazırlanan motorlarda aynı. |
| NR ve XeFG | 400 bin sıfırlama isteği 100 bin çağrıda toplandı. 16.912 çarpan senaryosunda gereksiz veya eksik istek görülmedi. 2,00 testinde 65.536 karede sıfır beklenmedik sıfırlama ve kesimli dizide 256 sıfırlama görüldü. |
| Kaynak denetimi | Sekiz yapay değişiklik reddedildi. XeFG, gecikme ve ayar korumaları geçti. |
| Dağıtım | Windows kurucusunda x86, x64, 2.2.1 yükseltmesi ve geri alma dahil 265 kontrol geçti. 59 kasıtlı bozuk paket reddedildi. 1.609 kayıt ve 20 Windows ikilisi incelendi. İki modeli içeren 1.225 NR dosyası değişmedi. |

Önceki test sürümünde 32 bit oyunun yardımcı programında AMD sağlayıcısının bulunmadığı varsayılmıştı. 2.2.1 bu dosyaları zaten kuruyor. Yükseltme testi artık iki DLL’nin konumlarını, SHA-256 özetlerini ve kurulum kayıtlarını yükseltmeden önce 2.2.1 paketiyle, sonra 2.2.2 paketiyle doğruluyor. Eski ve yeni sürüm dosyalarının birbirinin yerine kullanıldığı iki yerel deneme de reddedildi.

Yerel CPU sınamalarında AddressSanitizer ve UndefinedBehaviorSanitizer kullanıldı. Yerel sızıntı algılama kapalıydı. Fiziksel oyun ve GPU ölçümleri bekliyor. 2.2.2 için [sürüm iş akışı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50683992581) başarıyla tamamlandı. [Ayrı clang-format denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50683992571) başarısız. [2.2.1’deki kayıtla](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50663214203) karşılaştırıldığında aynı 62 dosyada toplam 19.821 biçim uyarısı, dosya başına da aynı sayılar görüldü.
