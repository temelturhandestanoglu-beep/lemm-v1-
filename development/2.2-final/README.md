# Lemmylevni 2.2 final — devam eden çalışma

Bu kayıt final paket değildir. Kullanıcının seçtiği 1/2/6 kapsamının incelenmiş kaynak değişikliklerini korur. Ürün kaynak revizyonu `05a27fe2607acb0a0f7e7b14862ffdbe4ad9cf7c`, kaynak ağacı `b3801ecdc8a8ec3ee010534d94176a848b4b3c6b`.

F5 maliyet azaltımı, gerçek OOM sonrası sınırlı toparlanma ve isteğe bağlı NR pozlama örnekleme düzeltmesi bağımsız incelemeden geçti. NR menüsünde model geri dönüşündeki gösterim süresi için küçük düzeltme final öncesi bekliyor. Yerel D3D12 derinlik kaynağının geç gönderim ve tüketici ömrü düzeltmesi sürüyor. Yeni final ZIP ve kurulum kabulü henüz yok.

## Kaynak kurtarma

Önce tam C4 kaynak arşivinin kendi restore.py aracı ile `ed158614d479f67b24c8f9bcde73ad9cef3f46fd` tabanını ve çevrimdışı geçmişini kurun. Bu dizindeki source-after-c4.bundle, C4 üzerine eksik commitleri ekler. SHA-256: `32101873646565c9de2455ca3072b94cb9139aa276781b2b551bab781a785c20`. Boyut: 118576 bayt. Bundle `HEAD` başlığı `05a27fe2607acb0a0f7e7b14862ffdbe4ad9cf7c` revizyonunu taşır. Tam final kaynak arşivi ayrıca üretilecektir.

C4 tam kaynak: https://chatgpt.com/library?file_id=libfile_fde3_f-ad1a6ca7983881918f44a41c94f1267f_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal

## Kanıt sınırı

review/ altındaki raporlar kaynak ve mevcut ham kayıt incelemelerini belirtir. Ham test dosyalarının tamamı final kanıt arşivine alınacaktır. Yazılım Vulkan, CPU simülasyonu ve derleme sonuçları gerçek oyun FPS/gecikme veya fiziksel GPU kalitesi değildir. Yeni native WARP kabulü henüz yürütülmedi.
