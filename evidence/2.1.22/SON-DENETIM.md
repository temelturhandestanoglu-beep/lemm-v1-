# 2.1.22 son yazılım denetimi

[Kalıcı yordam](../../docs/DENETIM.md) · [İlk sekiz düzeltme](SEKIZ.md) · [Ölçüm tasarımı](../../tests/lab222/fps/README.md)

Başlangıç `780a74201156f2295a0f7774d1ee16286f46c2bd`. Bir önceki `3dfe22ae` ile tek fark testte eksik üye düzeltmesi. Bu üye tekrar eklenmedi. İlk karşı örneklerin açıklamaları ve örnek çıktıları kullanılarak yeni sınamalar doğrudan üretim koduyla kuruldu. Adları verilen beş harici tanı betiği teslim edilen dosyalar arasında yoktu.

## Olay kayıtları

|Kimlik ve önem|İlk belirti ve kök neden|Düzeltme ve aynı girdinin sonucu|Kalıcı kanıt|
|---|---|---|---|
|G1–G5 yüksek|Açık profil seçimi DRS sayılabiliyor, bağımsız ağ değişimi erteleniyor, hareket biçimi erken değişiyor.|Gerçek oyun boyutu ve açık istek ayrıldı. 32/624 teslim edilemeyen profil 0/624 oldu. Ek 192 koşul da geçti. Geçici boyutta her çağrı kendi girdisini taşıyor.|[Grid yolları, tek kuyruk sınırı ve iptal](GRID-DENETIM.md)|
|F2 yüksek|SR ikinci değerlendirmesinde geçmiş siliniyor, gönderilmemiş liste sonraki filtre işlerini engelliyordu.|Canlı kayda göre yinelenen çağrıların yan etkisi önlendi. Geçmiş 999/1000, Reset ve son Release sonrasında ayrı ayrı 1024/1024 hazırlık.|[Liste, kuyruk ve maske ömrü](FILTRE-LISTE.md)|
|M1–M8 yüksek|Seçim, cihaz kabulü, yeniden başlatma ve etkin durum karışıyor. Kılavuzsuz pencere görünür kalıyor.|Kaydedilmiş profili koruyarak fiilî yolu uzlaştır. Bir ve altı kayıp karede pencere saklandı, dönüşte sıfırlama istendi. Eski profiller ve kişi girdileri de denendi.|[Menü ve gerçek sağlayıcı kararı](MENU-SON-DENETIM.md)|
|Ö1 yüksek|Benchmark222 Meter için yalnız toplam sayım, 9000 aralıkta 290 eksik NR yanıtını ve yalnız 37 kanıtı kabul ediyordu.|Gerçek çağrı sırası, oturum ve ardışık girdi kimliği eşleşir. 9001/9001 geçti. Eksik, eş sayılı yinelenmiş ve sırası bozuk kanıtlar reddedildi.|[Aynı örnek](../../tests/lemmylevni2/benchmark222.py), [değişen diziler](../../tests/lemmylevni2/audit_sequence.py)|
|Ö2 yüksek|Harici analizde aynı toplam süreye rağmen üç 500 ms ekran duraksaması CPU ölçümünde görünmüyordu.|Görüntüleme zamanları kendi kuyruk dağılımıyla karşılaştırılır. Üç duraksama ayrıca reddedildi.|[Ekran deneyi](../../tests/lab222/fps/test_measure.py)|
|Ö3 yüksek|Tek bir sahne olayı 1799 defa kullanıldığında 1800 fırsattan birinde çalışma tüm kollarda eşit olabiliyordu.|Tekil olay, neden, gerçek giriş ve QPC aralığı doğrulanır. Sabit 2× üretimde ve etkin filtre geçmişinde en az %99 kapsam ve en çok iki ardışık kayıp aranır. Dinamik çarpana sabit 2× uygulanmaz.|[Gruplu üretim ve geçmiş](../../tests/lab222/fps/measure.py)|
|Ö4 orta|trace komutu doğru sağlayıcı kanıtını düşürüyor, doğrudan çağrıdan farklı karar veriyordu.|Aynı kanıt kaydını okuyup karelerle eşleştirir. Tek doğrulanmış kesim CLI ve Python çağrısında kabul edildi. Yanlış dönem, sınır ve eksik kareler reddedildi.|[CLI karşılaştırması](../../tests/lab222/fps/test_measure.py)|
|K1 yüksek|Sadece başarı işareti yazılmış günlükler veya x86 bileşenleri eksik, 1502 baytlık sözde paket yerel iç denetimden geçebiliyordu.|Kaynak, komut, gerçek deneme sayısı, tam yol listesi, model ve PE mimarisi kontrolü eklendi. Bu örnekler reddedilir. Eski yükseltme paketinin süresi dolarsa iş durur.|[Yanlış onay kontrolleri](../../tests/lemmylevni2/denetim_kapi.py)|

Tablodaki sonuçlar yazılım deneyleridir. Geçici hazırlık ve kuyrukta fiziksel tamamlanma kanıtının olmadığı yolların sınırları ilgili kayıtlarda yer alır. Kök neden, giriş ve karşı testler bağlı dosyalardadır. Denetim sırasında bulunan her yeni kusur son adayın temiz tur sayısını sıfırlar.

## Sabitler ve sınırlar

- Görüntü ile gecikme karşılaştırmaları `9532cdcd`, `d0cff786`, `61846f32` ve `780a7420` kaynaklarına bağlı. [Tersine inceleme](../../tests/lemmylevni2/timing_review217.py) her katman için ayrı kaynak kimliği arar. [Piksel deneyi](../../tests/lab222/paired_rgba.py) üç güç için 240'ar karede RGBA, ağ girdisi, hareket ve geçmişi karşılaştırır. Ağın çıktısı kontrollü benzetimdir.
- Silver Optimized öncelikli inceleme profilidir. Temiz kurulum varsayılanı korunur. #503 ve Boiling ayrı, varsayılan kapalıdır. Birleşik E yalnız laboratuvarda kalır. [Komut sayımı](../../tests/lab222/ghost_cost.py) ile [bant genişliği hesabı](GHOST-TRAFIK.md) gerçek kart zamanı vermez.
- RX 9070 XT, Cronos, CoD2, fiziksel giriş gecikmesi ve gerçek oyun performansı ölçüm bekliyor. Aynı döngüdeki kareler bağımsız deney olarak sayılmaz. Yayımlama yetkisi bu belgeden çıkmaz.

## Windows deneyinin güvenilirliği

[Önceki koşuda](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52416010289/job/162139643994) kaynak HLSL karşılaştırma işlemi 0xc0000005 ile sona erdi. Çökme dökümü veya hata adresi yoktu. W1 ve W2 doğrulanmış bağımsız hatalardır. Bunların geçmiş işlemin çökme nedeni olduğu varsayılmaz.

- W1, yüksek. Deneyin `Gpu::Wait` yordamı işaretleme 1, tamamlanan 0 iken başarısız beklemeyi ve eksik işareti kabul edebiliyordu. Kaynak bırakma ve okuma öncesinde olay, bekleme, aygıt ve çit doğrulanır. [Sekiz sonuç](../../tests/lab222/wait_control.cpp) arasında yalnız iki kanıtlanmış bitiş kabul edilir. Ürünün bekleme davranışı değişmedi.
- W2, orta. Deneysel birleşik yolda 0. karede, sonra bağımsız yolda 8. karede tek bayt değiştirildiğinde ikinci hata gözden kaçıyordu. [Dönüş denetimi](../../tests/lab222/ghost_replay.cpp) şimdi ilk farkı araştırma sonucu olarak ayırır ve ikinci farkı her zaman reddeder.
- W3, inceleme. Kaynak ve gömülü programlar ayrı yürütülür. Her biri için önceden belirlenmiş üç ayrı süreç başlatılır. İlk hatada koşu başarısız olur. Boyutlar, mod, kare ve aşama kaydedilir. Başlangıç filtrelerinin ayrı deneyi MSVC AddressSanitizer ile çalışır. Kalan belirsizliği son koşunun kanıtıyla birlikte raporlayın.
