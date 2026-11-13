# Lemmylevni 1.4.1 kurtarma ve teslim planı

Amaç: Kullanıcının istediği 1.4.1 düzeltme sürümünü doğrulanmış 1.4.0 kaynak tesliminden yeniden üretmek ve kurulumlu tam paket olarak teslim etmek.

Taban: 715a1d4b574fa1b2feb14a74dda4a3bddb13c8bd; özgün kaynak arşivi SHA-256 2a1ef9860740ce9a0d7c745c67fa2b4129b926d1ed322e1447139c734889ca63. Kurtarılamayan önceki 1.4.1 revizyonuyla eşdeğerlik iddia edilmeyecek. Yeni yerel içe aktarma revizyonu a4f7e892629412e81c5c023ecc24cabcb9440e62.

Korunacaklar: Mochizuki tek NR motoru; mevcut görüntü çözünürlüğü ve modeller; MFG Unlocker ve XeFGFlipQueue=off; x86 proxy/x64 host; Türkçe arayüz; yedekleme, kullanıcı ayarları ve geri alma. FSR sonraki ayrı çalışmadır.

## Görevler

- [x] Kurtarma: sohbet, Notion, çalışma alanı ve arşiv kimliklerini doğrula. Kaynak 1.4.1 kayıp; 1.4.0 kaynak/paket SHA ve ZIP CRC doğrulandı.
- [ ] Kurulum: .exe adındaki DLL'nin ve desteklenmeyen x86 API/proxy eşleşmelerinin kabulünü gerçek üretim testleriyle yeniden üret, düzelt; mevcut kurulum davranışını koru. Sahip: installer agent.
- [ ] Derinlik: x86 DX9/DXGI yollarında tazeliği bir önceki kareden ayır; 120 karelik histerezis eski derinliği geçerli saymasın. Davranış testi önce başarısız, sonra başarılı olmalı. Sahip: depth agent.
- [ ] Fast Passes: Method4 ilk sonuç/kişi koruması bağımlılığını üretim kodunda incele, gerekli en küçük düzeltmeyi test et. Sahip: runtime agent.
- [ ] MFG: OpenGL/Vulkan girişinde istenen çarpanın SDK'ya iletimini incele; DXGI yolundaki doğrulanmış yaklaşımı kullanarak eksik iletimi düzelt ve test et. Sahip: root.
- [ ] Tek revizyonda derle: x64 OptiScaler, Mochizuki runtime, x86 proxy ve gerekli host; aynı kaynak ve derleme kimliklerini doğrula.
- [ ] Teslim: mevcut test kolektörü ve ek hata testleri, paket bütünlüğü ve Türkçe kurulum kontrolleri; kurulumlu tam ZIP, kaynak ZIP ve SHA256SUMS; dosyaları kalıcı kaydet ve Notion'a gerçek teslim kimliklerini ekle.

## Sınırlar

Gerçek Windows/RX9070XT/oyun testi yoksa açıkça belirt. CPU/yazılım Vulkan/çapraz derleme sonuçlarını oyun performansı veya evrensel uyumluluk olarak sunma. Mevcut bilinen yazılım Vulkan sınırı atlamasını raporla. Kullanıcının mevcut teslim talebi yeni tasarım/onay görüşmesi gerektirmiyor.

## Kararlar ve ilerleme

- Derleme için alan gerektiğinden yalnız arşivlenmiş eski sürümlerin yeniden üretilebilir .obj/.o/.pch ara dosyalarından 1.79 GB temizlendi; kaynak, paket ve kanıtlar korunuyor.
- Ana kaynak bu konuşmanın çalışma dizininde tutulacak. /home/agent önceki kayıp nedeniyle kullanılmayacak; geçici derleme alanı ayrı tutulabilir.
