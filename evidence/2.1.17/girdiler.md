# 2.1.17 · Hareket, renk alanı ve HDR pozlaması

[AmdBridge.cpp](../../OptiScaler/dlssnr/amd/AmdBridge.cpp) renk ve hareket vektörlerinin etkin alanını ayrı ayrı denetler. Örneğin 2048×1152 dokuda 1920×1080 etkin alan geçerlidir. Vektörlerin başlangıcı kaymışsa veya alanları dokuya sığmıyorsa o kare uzamsal NR ile devam eder. Bu vektörleri kullanan geçmiş ve Frame Reuse devreden çıkar. Renk alanı geçersizse oyun görüntüsü korunur ve sonraki uygun karede geçmiş sıfırlanır. SR sonrasında çıkış başlangıcı da denetlenir.

[MochizukiBackend.cpp](../../OptiScaler/dlssnr/backend/MochizukiBackend.cpp) geçerli HDR akışında aynı sekiz yuvalı 4 KiB halkayı, yedi kare gecikmeyi ve ölçek hesabını kullanır. Yeni 1×1 kopya ancak liste başarıyla bölündükten sonra devam listesine kaydedilir. Sıfırlama ve kesintiler önceki örnekleri geçersiz kılar. Geçerli örnek yoksa mod oyunun pozlama değerini iletmez. Sık sıfırlama veya çok geç bırakılan komut listeleri bu süreyi uzatabilir.

[LogicalList.h](../../OptiScaler/dlssnr/submission/LogicalList.h) ile bir yuvayı okuyup tekrar kullanmak için kaydın artık tekrar yürütülemeyeceğini ve GPU yazmasının bittiğini doğrularız. Önceki kuyruk henüz bitmemişken aynı liste başka kuyruğa taşınırsa yeni bir fence kullanılır. Önceki komut ayırıcısı ve devam listesi kendi sinyallerine bağlı kalır. Ek sinyal veya bekleme yok. Sinyal başarısızsa ilgili yuva yeniden kullanılmaz.

## Doğrulama

`python3 -B tests/lemmylevni2/input217.py` gerçek C++ giriş denetimini, pozlama işlevlerini ve komut listesi sınıfını D3D12 benzetimiyle çalıştırır. Aynı testin `--root ../base216` koşusunda 14 denetim başarısız oldu. Yeni kodda ASan ve UBSan kontrolleri geçti. Tekrar yürütme, başarısız Reset ve Signal, farklı kuyrukta daha erken biten iş ve cihaz kaybı da sınandı. Bu testler fiziksel GPU’da kare süresini veya HDR parlaklığını ölçmez.
