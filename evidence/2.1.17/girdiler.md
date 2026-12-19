# 2.1.17 · Hareket, renk alanı ve HDR pozlaması

[AmdBridge.cpp](../../OptiScaler/dlssnr/amd/AmdBridge.cpp) renk ve hareket vektörlerinin etkin alanını ayrı ayrı denetler. Örneğin 2048×1152 dokuda 1920×1080 etkin alan geçerlidir. Vektörlerin başlangıcı kaymışsa veya alanları dokuya sığmıyorsa o kare uzamsal NR ile devam eder. Bu vektörleri kullanan geçmiş ve Frame Reuse devreden çıkar. Renk alanı geçersizse oyun görüntüsü korunur ve sonraki uygun karede geçmiş sıfırlanır. SR sonrasında çıkış başlangıcı da denetlenir.

[MochizukiBackend.cpp](../../OptiScaler/dlssnr/backend/MochizukiBackend.cpp) geçerli HDR akışında aynı sekiz yuvalı 4 KiB halkayı, yedi kare gecikmeyi ve ölçek hesabını kullanır. Yeni 1×1 kopya ancak liste başarıyla bölündükten sonra devam listesine kaydedilir. Sıfırlama ve kesintiler önceki örnekleri geçersiz kılar. Geçerli örnek yoksa mod oyunun pozlama değerini iletmez. Sık sıfırlama veya çok geç bırakılan komut listeleri bu süreyi uzatabilir.

[LogicalList.h](../../OptiScaler/dlssnr/submission/LogicalList.h) ile bir yuvayı okuyup tekrar kullanmak için kaydın artık tekrar yürütülemeyeceğini ve GPU yazmasının bittiğini doğrularız. Önceki kuyruk henüz bitmemişken aynı liste başka kuyruğa taşınırsa yeni bir fence kullanılır. Önceki komut ayırıcısı ve devam listesi kendi sinyallerine bağlı kalır. Ek sinyal veya bekleme yok. Sinyal başarısızsa ilgili yuva yeniden kullanılmaz.

## Doğrulama

`python3 -B tests/lemmylevni2/input217.py` gerçek C++ giriş denetimini, pozlama işlevlerini ve komut listesi sınıfını D3D12 benzetimiyle çalıştırır. Aynı testin `--root ../base216` koşusunda 14 denetim başarısız oldu. Yeni kodda ASan ve UBSan kontrolleri geçti. Tekrar yürütme, başarısız Reset ve Signal, farklı kuyrukta daha erken biten iş ve cihaz kaybı da sınandı. Bu testler fiziksel GPU’da kare süresini veya HDR parlaklığını ölçmez.

## 2.1.17 içindeki ikinci kontrol

İlk adayda yalnızca çizim alanı değişirken de pozlama halkası sıfırlanıyordu. Dört karede bir 1920×1080 ve 1600×900 arasında geçen sabit pozlamalı 480 karede 2.1.16 ile 473, ilk adayla 0, düzeltmeden sonra 473 geçerli örnek alındı. İlk yedi karede henüz örnek bulunmuyor. Bu sayılar üretimin pozlama ve liste kodunu kullanan bir benzetimden geliyor. Model geçmişi her boyut değişiminde hâlâ sıfırlanıyor. Yalnızca aynı kaynağın etkin alanı değişirse bağımsız 1×1 pozlama verisi korunuyor. Eşzamanlı sahne kesimi, kaynak değişimi veya kurtarma tam sıfırlamaya öncelik veriyor. 256 karar bileşimi ve aynı karedeki kesim de sınandı. İlk 14 bulguya, daha sonra eklenen DRS ve kesim senaryolarının denetimleri dahil değildi.

Kapanışta bekleyen listeler aynı 30 saniye sınırını paylaşıyor. Ayrı sinyallerin beklenmesi 14 ve 16 saniyelik iki yapay gecikmeyle denetlendi. Normal kapanışta pozlama kaynağı kuyrukta yazma tamamlanana kadar komut listesinin referansıyla yaşıyor. Birinci veya ikinci kuyruğun tamamlanma nesnesi ayrılamadığında oyun komutları yine gönderiliyor. Tamamlanması doğrulanamayan nesneler güvenlik için işlem kapanana kadar bellekte kalabilir. Bu yol normal çalışmadaki bellek kazanımlarına dahil edilmedi.
