# 2.1.21 kurulum denetimi · 28 Aralık 2026

**Karar.** Kurulumda yanlış dosya taşıma ve etkin kalmış eski köprü düzeltildi. Oyun ikilileri, profiller, ağlar, kare üretimi ve zamanlama ayarları bu taramada değişmedi. Aşağıdaki boyutlar ölçülmüş dosya boyutlarıdır. Bir dosyayı çıkarmak tek başına oyun performansı kazandırmaz.

## İncelenen aday

- [Windows derlemesi ve çalışma zamanları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52178864862) `dd839d9a` kaydına aittir. Yerel doğrulamada bu ikililer ve gözden geçirilmiş kurucu kullanıldı. Son yerel kontrol kopyası `5af182ae` ile hazırlanmış 427.198.040 baytlık ZIP, SHA-256 `edba93643f1da4365653ad67b5837a9ce3c68a49d0fe0fe14e92e28a42616f71`. Bu çalışma, yeni kaynak için Windows kabulü sayılmaz.
- Karşılaştırma kaynağı yayımlanan 2.1.20 ZIP'i, SHA-256 `1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c`. Standart modellerin kaynağı 2.1.19.
- Arşivde 2.004 dosya var. Kurucu listeye göre 863 kopya üretir. Toplam 2.867 yolun 2.849’u aynı, 17’si değişmiş, yalnızca `kurulum/Recovery.ps1` eklenmiştir. Bu sayıya belgeler ve kurucu da dahildir. Oyuna yazılan dosya sayısı mimariye bağlıdır.
- İki standart model dahil NR dizinindeki 2.324 içerik öncekiyle aynı. Bu bulgu görüntünün bütün ayarlarda piksel düzeyinde eşitliğini kanıtlamaz. 232 RDNA 4 girdisi ve 88 ayrı ACO kaydı ayrıca denetlendi.

## Tekrar üretilen sorunlar

| Durum | Önce | Düzeltme ve karşı test |
|---|---|---|
| Yeniden kullanılan ZIP klasörü | OptiScaler, dlssnr-amd, openfg ve opensr altında kalmış dört dosya oyuna taşındı. Fazladan bir DLL, 32 bit kurulumda ikinci konuma da gitti. | Paket yollarının listesi ile dağıtılan ikililerin ve veri dosyalarının özetleri kontrol ediliyor. Listede bulunmayan kaynaklar atlanıyor. Kullanıcının ayrıca seçtiği NVIDIA dosyaları kendi denetiminden geçiyor. |
| 32 bit API değişimi | D3D9’dan DXGI’ye ve OpenGL’den D3D9’a geçerken başka bir köprü etkin kalabiliyordu. | Sadece önceki kurulum kaydında adı ve eşleşen özeti bulunan eski köprü, yeni köprünün etkinleştirildiği işlem içinde kaldırılıyor. İşlem kesilirse önceki kayıt ve DLL geri geliyor. Değiştirilen DLL korunuyor. |
| Çift özet | Aynı köprü için tekrarlanan özet kabul edildi. | Kurucu bu kaydı gördüğünde oyun dosyalarını değiştirmeden duruyor. |
| İç içe 64 bit bağımlılık | Düz eğik çizgi içeren makbuzda D3D12Core.dll kalıyordu. Bu durum Linux PowerShell’de üretildi. | İzin verilen dizinlerle karşılaştırma öncesi ayraçlar eşitleniyor. İçerik, sahiplik ve bağlantı kontrolleri sürüyor. |
| Kullanım belgesi | İki kurulum bölümü, eski sürüme dönüş talimatı ve birbirine karışan tarihsel sürüm bilgileri vardı. | Tek kurulum ve bakım akışı, hale önceliği, otomatik ayrıntının sınırları ve OpenFG açıklaması eklendi. Eski bilgiler sabit kayda bağlandı. |

İlgili dosyalar [Kur.ps1](../../lemmylevni/Kur.ps1), [Recovery.ps1](../../lemmylevni/Recovery.ps1), [64 bit kurulum](../../tools/install-amd-presr.ps1), [kaldırma](../../tools/uninstall-amd-presr.ps1), [kılavuz](../../lemmylevni/OKU.md) ve [işlem testleri](../../tests/installer221.ps1). [Kaynak denetimi](../../tests/lemmylevni2/timing_review217.py) yalnızca yeni Kur.ps1 farklarını geri çevirerek önceki sürümün sabit kimliğini denetler.

## Boyut ve kullanım kararı

| Grup | Gözlem | Karar |
|---|---|---|
| Eski ACO ve INT4 düzeni | Eski sekiz ağaçta 1.477 yol bulunuyor. Bunların 27’si etkin standart shader yollarına veri sağlıyor. Diğer eski shader’larla eşleşen 54 ACO kaydı ayrı saptandı. | 27 hedefi etkin konumda fiziksel dosya olarak tutan deneme düzeninde 793 NR yolu kaldı. Bu yerel kopya 204.305.821 bayt daha küçük. Sıkıştırılmış verideki tahmini fark 33,8 MB. Tam ürün korunuyor. |
| 32 bit bağımlılıklar | `OptiScaler64` ve altındaki `OptiScaler` dizininde aynı dokuz DLL bulunuyor. İkinci set 207.033.336 bayt. | Oyun klasöründe ölçüldü. ZIP bu DLL’leri birer kez taşır. Windows’ta dinamik yükleme doğrulanmadan ikinci konum kaldırılmamalı. |
| İki deneysel ışık dosyası | `experimental_lighting/GatherCS.cso` ve `ResolveCS.cso` dört denemenin hiçbirinde kurulmadı. Sıkışmamış toplam 17.916 bayt, sıkıştırılmış veri 4.068 bayt. | Sonraki paket düzeninde ilk çıkarma adayı. İlgili görüntü işlevinin tamamı hakkında çıkarım yapılmadı. |
| Doğrulanmış kopyalar | 863 hedefin içeriği kurulumda 127.448.920 bayt yer kaplıyor. Bazıları yukarıdaki eski grupta yer alıyor. | Aynı alanın ikinci kez tasarruf sayılmaması gerekir. ZIP’ten tek tek silinemez. |

Deneme düzeninde [Mochizuki seçimi](../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp), [INT4 koşulları](../../third_party/mochizuki/windows/src/core/nr_runtime.cpp) ve kayıtların shader anahtarları incelendi. 320 ayar ve geri dönüş durumu, iki modelin ağırlık hazırlaması, bozuk kayıtlar, eksik shader ve CPU plan kontrolleri geçti. Özel kaynak dizini kullanan geliştirici ayarları ve fiziksel karttaki çalışma kapsam dışındadır. Küçültülmüş düzen paketlenmedi. Böyle bir değişiklikte NR kopya listesi, onarım, yükseltme ve paket yolu doğrulamaları birlikte ele alınmalı.

32 bit bağımlılıkların ikinci konumunu kaldırmadan önce [yardımcı uygulama](../../tools/dx9-x86/host.cpp), [yükleyici](../../OptiScaler/dllmain.cpp) ve [arama yolları](../../OptiScaler/Util.cpp) birlikte sınanmalı. DX9, DXGI ve OpenGL ile temiz açılış ve oyun içi kare üretici değişiminde tüm kütüphanelerin doğru kopyadan yüklendiği gösterilmeli.

## Sınama kapsamı

- PowerShell 7.5.2 ile Linux’ta temiz ve artık dosyalı klasörlerden 32 ve 64 bit kurulum, kaldırma ve 2.1.20’den yükseltme denendi. Windows yardımcı sürecinin adı yerel denemede pwsh olarak uyarlandı. 2.1.20’de yol ayraçları da uyarlandı. Testte hiçbir oyun veya paket DLL’si yürütülmedi.
- Ayrı bir küçük sınamada ilk kurulumda yedeklenmiş kullanıcı D3D9 dosyası, OpenGL’ye geçip modu kaldırınca aynı içerikle geri geldi. Bu sınamada kullanıcının yedeklemeyi seçmesi test kopyasında canlandırıldı.
- İki mimaride kayıt dosyaları, değiştirilmiş INI, ReShade ve oyun yürütülebilirinin içerikleri kontrol edildi. 64 bit temiz kaldırmadan sonra 70 boş dizin kalabildi. Önceden var olabilecek kullanıcı dizinleri topluca silinmedi.
- Yerel birim testleri 36/36 geçti. Kurtarma, kesinti, 20 kurma ve kaldırma çevrimi, önceki sürümlerden ayar geçişi ve sahte kaynaklarla OpenFG geçişleri sınandı. Kaynak kontrolleri, PowerShell sınamaları ve Windows WARP birbirinden ayrı sonuçlardır.
- Oyun içinde gecikmenin kaç ms düştüğü, Silver OPTIMIZED görüntüsü ve patlamalarda NR sürekliliği doğrulanmadı. Bu belge bir sürüm yayımlama onayı değildir.
