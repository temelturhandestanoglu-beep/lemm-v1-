# Lemmylevni 2.1.20 · Yayın ve test raporu

[Kurulum paketi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.20/Lemmylevni-2.1.20-Tam-Kurulum.zip) · [Sürüm notları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.20) · [Kullanım kılavuzu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/lemmylevni/OKU.md) · [Çalışma dizini](../../DAL-ENVANTERI.md#çalışma-dizini)

## Yayımlanan sürüm

[Ana paket](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.20) · [Sabit kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.20) · [15 test işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52145065267) · [Yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52162654903)

`kaynak/2.1.20` ve `lemmylevni-2.1.20` aynı [`ad0e36ff6a0ab158e46c557c46843413590fe635`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ad0e36ff6a0ab158e46c557c46843413590fe635) kaydına bağlıdır. Geliştirme dalı `work/lemmylevni-2.1.20`. Test 3 üzerine dört Fast Pass yöntemi getirildi. Temiz kurulum standart Small ve Gerçek geçişlerle başlar. Sade V3, Ekstrapolasyon ve eski profiller korunur. Ortak Hızlı menüde yoktur.

| Kayıt | Değer |
|---|---|
| Kurulum | [Lemmylevni-2.1.20-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.20/Lemmylevni-2.1.20-Tam-Kurulum.zip) · 425.753.596 bayt |
| GitHub yayını ve dosyası | `499966836` · `954240211` |
| ZIP SHA-256 | `1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c` |
| İçerik listesinin SHA-256 özeti | `7390d09913cd8f9d455598836334d5db403417d4ad6e66fe89844dfd6339ba0f` |
| Derleme, çalışma zamanları ve test ZIP’i | `17993141522` · `17992615211` · `17996271026` |
| Yayın akışı | [Tek kullanımlık tetikleyici ve sabit özetler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/d7315f0000654dc5fca084f44788862f6c3bf25f/.github/workflows/surum-yayimla.yml) |

## Test 3 üzerine yapılan değişiklikler

[2.1.19’dan itibaren tüm değişiklikler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/08e6440e1a0250d5216ef05683cd36f4d92cb896...ad0e36ff6a0ab158e46c557c46843413590fe635) · [Test 3’ten sonraki dosyalar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/f94347547fea396495eaa083221f0afca5b5f3f4...ad0e36ff6a0ab158e46c557c46843413590fe635) · [14 çalışma başlığı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/evidence/2.1.20/README.md) · [Mochizuki düzeltmeleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/evidence/2.1.20/mochi/README.md)

1. [85b7f493](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/85b7f493099546d1bb027e7a4fcdf9c9bd4649d3) ile iki menü ve çalışma zamanı bağlantısına Geri besleme, Karma, Düzenleme gücü ve Dönüşümlü eklendi. Türkçe metinler, oyuncu kılavuzu ve profil testleri güncellendi.
2. [İlk koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52144252645) eski SDR testindeki eksik yapılandırma alanını açığa çıkardı. [3e13e00f](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/3e13e00f0d453c187f66ba81bc4d23156eb64d23) bu alana ve diğer dört yöntem için 768 ek denetime yer verdi. [Ara koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52144879995) son kayıt gelince kuyruktan çıktı.
3. [ad0e36ff](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ad0e36ff6a0ab158e46c557c46843413590fe635) Düzenleme gücü çeviri anahtarını oluşturulan dizine ekledi. Zamanlama denetiminde önce yeni parçalar doğrulanıyor, ardından eski koda dönüştürülerek önceki denetimler uygulanıyor. Paket yalnız bu son kaydın [başarılı koşusundan](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52145065267) alındı.

Son koşunun [ilk denemesinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52145065267/attempts/1) Mochizuki kaynak denetimi için gereken `imgui-nr` indirmesi HTTP 503 yanıtı aldı. Diğer on iş geçti. [İkinci deneme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52145065267/attempts/2) aynı kodla başarısız işi ve ona bağlı işleri tamamladı. Denetimler ve kaynak sürümleri aynı kaldı.

### Profil ve görüntü davranışı

[Seçici](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/OptiScaler/dlssnr/DlssNr_Menu.cpp) · [Ayarlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc) · [Mochizuki bağlantısı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/OptiScaler/dlssnr/backend/MochizukiBackend.cpp) · [Parlak kenar koruması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/OptiScaler/dlssnr/amd/GoruntuKoruma.h)

| Profil | Etkin seçim |
|---|---|
| Gerçek geçişler açık | Saklı hızlı tercihler yok sayılır. |
| Hızlı mod ve Ekstrapolasyon açık | Ekstrapolasyon önceliklidir. |
| Hızlı mod, Ekstrapolasyon kapalı, yeni alan yok veya 0 | Sade V3 ve önceki güç ayarı kullanılır. |
| Hızlı mod, Ekstrapolasyon kapalı, `MochizukiRenoFastVariant` 1–4 | Sırayla Geri besleme, Karma, Düzenleme gücü ve Dönüşümlü seçilir. |

Yeni anahtar yalnız ana uygulamada tutulur. Eski gizli `MochizukiRenoFastMethod` alanı kendiliğinden etkinleşmez. Dönüşümlü birinci ön ayarı kullanır. Sade’nin iki aşamalı özel kuralı bu yönteme uygulanmaz. Test 3’ün görüntü programları ve çalışma zamanı arayüzü aynı kaldı.

## Doğrulama

| Denetim | Sonuç |
|---|---|
| [Menü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/tests/lemmylevni2/nr_menu218.py) | 31.986 kontrol geçti. İki görünümün her birinde 7 × 7 seçim çifti sınandı. |
| [Profil](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/tests/lemmylevni2/profile218.py) | 4.608 eski ve 420 ek kaydetme ve yeniden yükleme örneği geçti. |
| [Ayar dönüşümleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/tests/lemmylevni2/fast_controls217.py) | 7.560 profil ve kenar koruma yolu, 2.240 gerçek–hızlı–gerçek dönüşü, 67.200 güç değişikliği geçti. |
| [Türkçe metinler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/tests/lemmylevni2/menu_tr210.py) | 1.746 temel ve 200 ek metin, 256 dil değişimi ve 167 RenoDX etiket ve yardım satırı denetlendi. |
| [Görüntü dosyaları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/tests/lemmylevni2/visual220.py) | 279 dosyanın 277’si 2.1.19 ile aynı. Yeni GPU tamamlanma başlığı ve Sade’ye özgü koruma koşulu ayrıca doğrulandı. |
| [Kaynak testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/tests/lemmylevni2/run.py) | Yerel denetimler 36/36 geçti. Yerel ortamın süreç izleme kısıtı nedeniyle LeakSanitizer bu tekrarda kapalıydı. CI ayarları değiştirilmedi. |
| [Yayın öncesi testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52145065267) | 15/15 başarılı. Windows, WARP, yazılımsal Vulkan, hareket, renk, kurulum, 2.1.19’dan yükseltme, sistem, katman ve 32 bit köprü açılışları dahildir. |
| [Bağımsız paket doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52162654903) | Test ZIP’inin 2.003 girdisi yeniden hazırlanan kurulumla bayt bayt eşleşti. Kurulum ve yükseltme tekrar sınandı. Taslaktan indirilen tek ZIP, test edilen ZIP ile eşleşti. |

### Ek yazılımsal Vulkan deneyi

[fast217.cpp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/tests/fast217.cpp) ve [fast217.comp](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ad0e36ff6a0ab158e46c557c46843413590fe635/tests/fast217.comp) temel alınarak gerçek RenoDX geçiş programları llvmpipe üzerinde iki yapay ağ işleviyle çalıştırıldı. 128 × 72 çözünürlükte altı sahne, her biri 12 kare. Ekstrapolasyon, Geri besleme, Karma, Düzenleme gücü ve 2–8 aşamalı Dönüşümlü için 11 yapılandırma kullanıldı. Her yapılandırma geçerli, aralıklı kaybolan ve hiç bulunmayan hareket verileriyle çalıştı.

İki ağda toplam 22 karşılaştırma geçti. Kontroller dahil 4.896 kare işlendi. Geçerli hareketle tüm yapılandırmalar birbirinden ayrıldı. Hareket verisi kaybolduğunda ona bağımlı yöntemler tek normal geçişe döndü. Kesme anında eşdeğer hareket bilgisine sahip kontrolle eşleşme sağlandı. Vulkan doğrulama katmanı eşzamanlama hatası bildirmedi. Bu ek deneyde Small ve Silver yerine sentetik ağlar kullanıldı.

### Oyun açıkken yöntem değiştirme deneyi

Aynı RenoDX nesnesinde Gerçek 2×, Sade V3, Ekstrapolasyon, Geri besleme, Karma, Düzenleme gücü ve Dönüşümlü 2–8 olmak üzere 13 durum sınandı. Bir durumdan farklı bir duruma 13 × 12 = 156 yönlü geçiş vardır. Bunların 42’si yalnız Dönüşümlü’nün aşama sayısını değiştirir. Yöntem değişimi sırasında dışarıdan sıfırlama gönderilmedi.

Her geçişin ardından 11 kare, o ayarla yeni başlatılmış bir RenoDX nesnesinin aynı girişlere verdiği yanıtlarla karşılaştırıldı. İki yapay ağda da aynı üç senaryo yürütüldü. Kare numaraları sıfırdan başlar.

| Senaryo | Her ağdaki geçiş | Karşılaştırılan kare | Ağ çağrısı | Geçmiş girdisi |
|---|---|---|---|---|
| Hareketli nesne, kesintisiz hareket verisi | 156 | 1.716 | 2.196 | 960 |
| Açılan yüzey, 3, 4 ve 7. karelerde veri yok | 156 | 1.716 | 2.892 | 480 |
| Kamera dönüşü, ilk iki karede veri yok, 9. karede sahne kesmesi | 156 | 1.716 | 2.544 | 672 |
| **İki ağ toplamı** | **936** | **10.296** | **15.264** | **4.224** |

Bütün karelerde RGB çıktıları, ağ girdileri, sunulan geçmiş tamponları, yuvalar ve sıfırlama işaretleri temiz başlangıçla bayt düzeyinde aynıydı. Kontrol için ayarı değiştirmeden akış sürdürüldüğünde geçmiş kullanan 10 durumda beklenen fark gözlendi. Bu denetim, yöntemler arasında geçmiş taşınmasını sınar. Aynı yöntemle oynarken karakterin arkasında iz oluşup oluşmadığını ölçmez.

## Oyunda doğrulanacak noktalar

- RX 9070 XT’de Silver OPTIMIZED ve Sade 2,00 ile aynı kayıt noktasında hareketli kenarı, ışık geçişini ve koyu yüzeyi karşılaştırın. Gerçek iki geçişi referans alın. Sade V4 ve ilk iki kare denemeleri [araştırma dizininde](../../DAL-ENVANTERI.md#ayrı-tutulan-araştırmalar) kaldı.
- 4K ve geniş ekranlarda Dönüşümlü için aşama sayısını artırmadan önce bellek kullanımını ve sahne geçişini kontrol edin. Sayı arttıkça daha fazla geçmiş görüntüsü tutulur.
- Pencere boyutu değişiminden sonra Insert menüsünü, klavye ve fareyi kontrol edin. Eski oyunlarda patlama sonrası görüntüyü gerçek sahne kesmesinden ayrı değerlendirin. Fiziksel FPS, giriş gecikmesi ve iz azalması ölçülmedi.

## Depo temizliği

[Altı geçici dosya](gecici-dosyalar.tsv) silindi. Toplam 599.759.986 bayt. [Temizlik kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52145224558) korundu. Çalışma dalları, araştırmalar, önceki kaynaklar, etiketler ve kurulumlar korundu. Temizlik ve tek seferlik yayın tetikleyicileri kaldırıldı.
