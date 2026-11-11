# NR komut listesi kilit düzeltmesi

Kullanıcının PBZ oturumu 1.4.1 `230b194c57d6` DLL'ini yüklemiş.
`amd_bridge(2).log` içinde 18.465 `resource deadlock would occur` satırı var.
Mochi modeli hazırlanmış; XeFG context ve MFGUnlocker yüklenmiş. Bu kayıtlar
başarılı NR sunumu veya üretilen kare sayısı kanıtı değildir.

## Kaynakta doğrulanan hata

`GameSubmissions::Reserve`, lifecycle mutex'ini tutarken özel native komut
listesini Reset ediyor veya eski kaynakları bırakıyordu. D3D12 Reset/Release
hook'u `AmdBridge::LutListReset -> GameSubmissions::Recycled` yolundan aynı
mutex'i tekrar alıyordu. Sürücü çağrıları eşzamanlı callback yaptığından bu
kilit düzeni hatalıdır. Windows MSVC'nin non-recursive mutex'i hata verebilir.

Artık yalnız GPU işi bitmiş ve oyun listesi reset edilmiş slot lifecycle kilidi
altında ayrılır. Native hazırlık ve callback'ler bu kilit bırakıldıktan sonra
çalışır; hazır slot kilit altında yeniden yayımlanır. Ayrı reservation mutex'i
iki Reserve işleminin aynı ring konumunu kullanmasını engeller. GPU tamamlanma
ve reset şartları gevşetilmez; başka oyun listelerinin bildirimleri korunur.

## Kanıt ve sınır

`tests/pre_sr_recycle_reentry_145.py` gerçek Reserve/Recycled gövdelerini
kullanır. Windows mutex davranışı ve sürücü/COM çağrıları CPU doubles ile
temsil edilir. Düzeltme öncesinde yeniden giriş hatası üretir; düzeltme sonrası
Reset, callback, diğer liste bildirimi, Release ve başarısız Build sonrası
yeniden deneme ASan/UBSan altında geçer. LeakSanitizer kapalıdır.
Bağımsız kod incelemesinde kritik/önemli bulgu yoktur.

Bu test fiziksel GPU/PBZ testi değildir. FPS overlay'in görünmemesi ve XeMFG
üretiminin durması için aynı kök neden henüz kanıtlanmadı. Bunlar çözülmüş
olarak etiketlenmez. Önceki açılış crash incelemesi ayrı ve ertelenmiş iştir.

Küçük yama doğrulanmış 1.4.1 tabanı veya 1.4.1 manuel ton yaması üzerine,
çekirdek dosyası ve mevcut işlemsel yedek/geri alma sistemiyle uygulanır.
Yeni çekirdek sürümü 1.4.5'tir; manuel ton düzeltmesini de içerir. Aynı ikili
1.4.5 tam pakete girer. Eski oyunlara FSR renderer bağlantısı halen tamamlanmadı.
