# Aynı girdinin ikinci değerlendirmesi ve gönderilmemiş DX12 listesi

Yerel yazılım deneyi, başlangıç kaydı `780a74201156f2295a0f7774d1ee16286f46c2bd`. İlk hata kanıtı bu kayıt üzerinde, onarım kanıtı aynı kaydın yalıtılmış kaynak kopyasında üretildi. Son ürün SHA’sının CI sonuçları ayrıca değerlendirilir. İlk incelemenin beş tanı betiği eklerde yoktu. Yazılı tekrar adımlarıyla eşdeğer girdiler kuruldu.

## Kapsam

`tests/lemmylevni2/boil_filter222.py` var olan testin içinde `tests/lab222/filter_chain.cpp` dosyasını derler. Kullanılan üretim bölümleri `CommandListProxy` başarılı Reset ve son Release bildirimi, `MochizukiBackend::Record` giriş kararı ve kare kimliği, `FinishRecord`, gerçek iş rezervasyonu, gönderim, `ListRecycled`, `AmdBridge` filtre çağrıları, `BoilPass`, `BoilFilter` ve `Ghost503` kayıtları ile kişi yakalamasının gönderim ve iptalidir. Sayım, kaydedilen shader sabitlerindeki geçmiş bitini ve gerçek tanımlayıcı yuvasını okur.

D3D12 aygıtı, saat, sürücü, modelin çıkarım sonucu ve maske ile kararlılık geçişlerinin çizimi denetimli test nesneleridir. Son ikisinde köprünün süreklilik isteği ve geçersiz kılma çağrıları sayılır. Burada model, oyun, fiziksel GPU, bütün NGX çağrısı veya gerçek FPS çalıştırılmadı. Her girdi için iki geçişin de uygun olduğu filtre deneyiyle köprünün kesme anında #503’ü devre dışı bırakması ayrı denetimlerdir. Hazır kayıt sayısı, gösterilen veya kaybolan oyun karesi sayısı değildir.

## Tekrar ve kapatma

| Kimlik ve önem | En kısa örnek ve önceki gözlem | Kök neden ve kalıcı kontrol | Yerel sonuç |
|---|---|---|---|
| F2.1 yüksek, geçmiş kaybı | Bekleyen bir işi aynı liste veya ikinci liste ile yeniden değerlendir. 1.000 gerçek girişte kontrol 999, kopyalı deneme 0 geçmiş kullanımı. Seri ve #503 gözlemi 2.000’e çıktı. | Boş dönüş ikinci bir kesinti sayılıyordu. `AmdBridge::Run` yayımlanmış işi önceden tanır. Arka uçta fark edilen kopyada da ardıl geçişlerden önce çıkar. Eğrilmiş girişte kimlik özgün renk, boyut ve jitter değerlerinden gelir. | Yalnız #503, yalnız Boiling ve ikisi birlikte 999/1.000. İki filtre kapalıyken çizim 0. Tüm kiplerde maske ve kararlılık 999, seri 1.000. #503 açıksa gözlem tam 1.000, kapalıysa 0. |
| F2.2 yüksek, sessizce kilitlenen filtre | Kayıttan sonra gönderim olmadan başarılı Reset veya son Release, ardından başka listede 1.024 uygun deneme. Her iki durumda hazır 0, sinyal 0. | Arka uç işi bırakıyor, filtre beklemeyi sürdürüyordu. `ListRecycled` yalnız eşleşen iş iptal edilirken `DiscardRecording` çağırır. Aynı listeyi gönderim ve iptal birlikte sahiplenemez. | Her iki yolda da 1.024/1.024 hazır ve 1.024 sinyal. İlk kullanım eski geçmişi reddetti. Başarısız Reset, farklı liste ve son olmayan Release işi korudu. |
| F2.3 yüksek, kaynak ömrü | Yedi meşgul yuva varken son yuvayı tekrar iptal et. İlk onarımda görüntüleme iş parçacığına ait bilet iptal sırasında 8’den 7’ye değişti. | İptal geri çağrısı artık yalnız geçersizlik ve geri alma isteğini yayımlar. Yuva ve kullanım biletlerini bir sonraki başarılı `Ready` sonrasında çizim iş parçacığı geri alır. | 64 kez yalnız sekizinci yuva kullanıldı, ilk yedi yuvaya dokunulmadı. Dolu halka, boyut değişikliği, aygıt kaybı ve hatalı Signal sırasında kanıtsız kullanım olmadı. |
| F2.4 yüksek, maske belleği | A kuyruğunun eski okuması sürerken B kuyruğunda ikinci yakalama. Önce yeni sinyal aynı sayacı 2’ye çıkarabiliyordu. | `PersonPartition::Submitted` kopyayı gerçek kuyruğuyla tutar. Yalnız aynı kuyruğun sonraki başarılı sinyali geride kalan kopyaları kapsar. Yaş, yeniden kullanılan adres ve 24 bitlik veri işareti tek başına bırakma kanıtı değildir. | B, A’nın işini tamamlanmış gösteremedi. Başarısız sinyalden sonra Reset kopyayı bırakmadı. Sonraki başarılı B sinyali B’ye ait üç kopyayı kapsadı. |
| F2.5 orta, eşzamanlı ikinci çağrı | Gönderici iş kilidini tutarken ikinci çağrıyı tanımayı dene. İlk onarımdaki deneme kilidi iki listeyi de kaçırdı. | Tek SR yazıcısı `AmdBridge::Run` zaten kare kilidini tutar. Sadece bu örneğin `FinishRecord` işlevi listeyi gerçek rezervasyondan sonra yayımlar. Geri çağrılar son kare kimliğini değiştirmez. `PendingDuplicate` listeyi bir kez okur. | Kilit tutulurken erken eşleşme doğru. Bilinmeyen aralıkta ilk sıfır jitter ikinci listeyi doğrulamıyor. Boş liste ve iptal sırasındaki eski kimlik reddedildi. |

İlave karşı örneklerde farklı renk ile 1.024 gerçek kesinti bekleyen işi ve kaynaklarını korudu. Geç gönderimden ve gerçek boş sonuçtan sonra ilk yeni giriş eski geçmişi kullanmadı, bir sonraki geçerli giriş kullandı. İptal sırasında ikinci kayıt denenirken ve aynı adres tekrar kullanılırken 24 turda altışar eşzamanlı bildirim iş başına tek iptal üretti. İş iptali sırasında `frameMutex` alınmaz. Maske yakalaması kendi mevcut kilidini kullanır.

Farklı kuyruğa geçişte eski işin tamamlandığı önceden kanıtlanmışsa yeni kuyruğun ilk sinyali de tamamlanana kadar kayıt yapılmaz. Yeni kayıt geçmişsiz başlar. Eski kuyruğun tamamlanması bilinmiyorsa veya Signal başarısızsa güvenli tarafta kalınır. Böyle bir durumda isteğe bağlı filtre bu örneğin geri kalanında kullanılamayabilir. Maske kopyalarında aynı kuyruğun sonraki başarılı sinyali veya gerçek iptal yoksa ilgili yuva korunur. Bu durumlar otomatik kurtarma kanıtı değildir. Yeni GPU beklemesi veya sürekli sorgu eklenmedi. Sade, FG, sunum sırası ve gecikme ayarları değiştirilmedi.

## Çalıştırma

Linux, Python 3.12.14, g++ 14.2.0, C++20, `-ffast-math`, AddressSanitizer ve UndefinedBehaviorSanitizer. Bu örnekler bağımsız kullanıcı denemeleri değildir. Olasılık veya gerçek cihaz hız tahmini çıkarılmaz.

```sh
for seed in 222 456789 2147483647; do
    LEMMY_AUDIT_SEED="$seed" python3 -IB tests/lemmylevni2/boil_filter222.py || exit 1
done
python3 -IB tests/lab222/ghost_cost.py
```

| Tohum | Gerçek giriş | Kayıt | Ek kopya | Kayıt sonrası iptal | Sonuçsuz giriş | Geçmiş |
|---:|---:|---:|---:|---:|---:|---:|
| 222 | 4096 | 3638 | 5560 | 551 | 458 | 2733 |
| 456789 | 4096 | 3659 | 5537 | 516 | 437 | 2820 |
| 2147483647 | 4096 | 3654 | 5470 | 504 | 442 | 2815 |

Bunlara ek olarak sabit dizi her çalışmada dört filtre durumu, kontrol, aynı ve ikinci liste ile erken ve geç tanıma yollarını toplam 20 × 1.000 girişte sınar. `ghost_cost.py` kapalı yolda filtre kaydı için sıfır tanımlayıcı, çizim, sinyal ve tahsis gözledi. İlk kuyruk düzeltmesi, yeni kuyruktaki ilk iş bitmeden kayda izin vererek bu testin var olan olumsuz kontrolüne takıldı. Koşul korunarak iki tarafın da tamamlanması zorunlu kılındı.

İlgili yerel testler `boil_pass222`, `ghost503_runtime`, `nr_overlap222`, `reuse217`, `bridge217`, `bridge_submit`, `input217`, `age502`, `person222`, `benchmark222`, `first_use222`, `foveation210`, `profile221` ve `gputime215` geçti. Windows için `tests/lab222/ghost503.cpp` gerçek kapalı listeyi çalıştırmadan Reset eder ve aynı adreste ilk FP16 sonucu ile sonraki hareketli kenarı sınar. WARP ve GPU doğrulaması için son adayın Windows günlüğü gerekir. Gerçek sürücüde kuyruk geçişi ve görüntü deneyi ayrıca ölçüm bekler.
