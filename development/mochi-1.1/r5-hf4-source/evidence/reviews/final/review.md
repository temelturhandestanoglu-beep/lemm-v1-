# HF4 bağımsız bütün dal incelemesi

Kaynak kararı **hazır**. Kritik 0, önemli 0, küçük 1. İncelenen HEAD `64eb916841dab051fd268a6f8592b1a07419dedf`, temel `e0419abf2e98fce63f99b32e9db349fe404280e2`.

## Kapsam ve sonuç

- PresentExperimental.h:217, 1975 ve LmxxfBackend.cpp:1212 üzerinden kopya, durum geçişi, gerçek üretici ve erken sinyal sırası takip edildi. PresentExperimental.h:2364 ve 2731 aynı yetkili tamamlama örneğine bağlanıyor. F5 kendi readback sahipliğini ayrıca denetliyor. Pending örnek sonradan Ready olamıyor. Post ve SDK kaynaklarının gerçek kimliği, son yazarı ve yaşam süresi ayrıca incelendi.
- MochizukiNrRuntime.cpp:1753 kurulu anahtarın kapasitesini koruyor. nr_renodx.cpp:2334 iki increment bankasını sıfırlıyor. Kademeli tohumlama, aktif sayının packed pyramid dispatch ile eşleşmesi, Trust için gerçek yazıcı ya da nötr temizleme ve seed callback'in pozitif warmup davranışı incelendi.
- HostProgress.h:168 ve 190 özgün zamanı ve parent detail değerini geri yüklüyor. Güncel hata bilgisi yeniden okunan snapshot üzerinden korunuyor. Eski wire alanları ve callback değer kategorisi değişmiyor. PresentExperimental.h:2803 status kopyası için beklemiyor.
- Değişen fixture bağlılıkları, kaldırılan assertion'ların yeni sözleşmedeki karşılıkları, workflow kaydı, iki sürüm etiketi ve vendor SHA-256 değerleri karşılaştırıldı. Ek tam test dizisi yürütülmedi.

## Critical

Bulgu yok.

## Important

Bulgu yok.

## Minor

`provenance/mochi110-upstream.json:10010` başlık dosyasının aktif slot ve kurulu kapasite durumunu dışarı açtığını bildiriyor. `third_party/mochizuki/windows/src/core/nr_renodx.hpp:240` mevcut metodun açıklamasını güncelliyor. İki sayaç özel uygulama alanı olarak kalıyor. Provenance açıklaması kapasite yeniden kullanım sözleşmesini belgelediğini belirtmeli. Hash ve ABI etkilenmiyor.

## Declined to judge

Eski 187 ms aralığının sürücü çağrısı, gerçek donanımda süre kazanımı, oyun ve görüntü kalitesi için çalışma kanıtı yok. Nihai Windows derlemeleri, 48 workflow grubu, PE uyumluluğu ve ZIP kimliği ayrı yayın kapılarıdır. Kaynak kodu ve index değiştirilmedi.
