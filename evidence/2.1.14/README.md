# Lemmylevni 2.1.14 · Sürüm doğrulaması

[2.1.14 tam kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.14) · [Kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/5c1e4b990385f1450f6375293057fc6d44e22ce3) · [2.1.13 ile farklar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/b78b5356fda0624f7f3f0bdeec8029e1e37f2f0c...5c1e4b990385f1450f6375293057fc6d44e22ce3) · [Derleme ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50130490235) · [Yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50136608554)

**2.1.13 ile karşılaştırılan 689 görüntünün tamamı aynı çıktı.** Windows WARP testlerinde hareket ve derinlik verileri de 605 karede eşleşti. İşlem sayılarındaki düşüş, fiziksel ekran kartında ne kadar hız kazanıldığını göstermiyor. Bu sürümde oyun FPS’si, kare süreleri ve giriş gecikmesi ölçülmedi.

## Eski oyunlarda hangi işlemler azaldı?

Aşağıdaki sayılar [işlemci benzetiminde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50130490235/job/154576187736) aynı girdilerle iki sürümün çağrıları sayılarak elde edildi. Kareler farklı senaryolardan geliyor. Satırlar birbiriyle toplanamaz.

| İşlem | Deneme | 2.1.13 | 2.1.14 |
|---|---|---:|---:|
| Hareket ve derinlik tamponlarını temizleme | Üç biçim ve biçim geçişleri dahil 321 kare | 588 | 148 |
| Aynı tamponları temizleme | Kararlı 121 kare | 242 | 0 |
| Optik akış için ara görüntü kopyalama | Aynı 121 kare | 121 | 25 |
| Yapay derinliği temizleme | Black Ops II, 30 yapay derinlik karesi | 30 | 1 |
| Yapay derinliği temizleme | Black Ops II, 40 karede derinlik kaynağı değişimleri | 25 | 3 |

- **World at War** için geçerli BGRA8 yolunda optik akış doğrudan giriş dokusunu okuyor. Denemede 59 çalıştırmada hiç ara kopya yapılmadı. Son çizim hâlâ piksel gölgelendiricisini kullanıyor. D3D12 kaynak durumu düzeltmesi nedeniyle NR yanıtının çiziminde iki ek geçiş var. Sürücüdeki maliyeti ölçülmedi.
- **Black Ops II** için 2560 × 1440 RGBA8 senaryosunda güncel 32 bit köprü oyundan yalnızca renk alıyor. Kullanılan derinlik yapay. WARP’ta bu yapılandırmanın 30 karesine ek olarak gerçek derinlikli 30 ve iki kaynak arasında geçişli 40 kare sınandı. Gerçek oyun veya süreçler arası doku paylaşımı çalıştırılmadı.
- **RGBA8** için 180 optik akış çalıştırmasında ara kopya yoktu. RGB10A2’de gereken dönüştürme 59 çalıştırmanın tümünde korundu. Son birleştirme bundan ayrı bir adım. RGBA8 ve RGB10A2’de uygun NR yanıtı doğrudan arka tampona kopyalanıyor.
- **Kişi koruması** kapalıyken her karede hazırlık çağrısı yapılmıyor. D3D9 veri aktarımı ve D3D12 ile Vulkan arasındaki aktarım yöntemi korundu.

## Görüntü ve kaynak durumu

[Windows WARP görüntü testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50130490235/job/154576187560) son görüntünün yanında etkin olduğu karelerde HUD maskesini, önceki kareyi ve zamansal geçmişi de karşılaştırdı.

| Görüntü boyutu | Çıktı | HUD maskesi | Önceki kare | Zamansal geçmiş |
|---|---:|---:|---:|---:|
| 323 × 193 | 286 | 270 | 270 | 172 |
| 643 × 367 | 215 | 203 | 203 | 130 |
| 1920 × 1080 | 100 | 100 | 100 | 69 |
| 2560 × 1440 | 48 | 48 | 48 | 39 |
| 3840 × 2160 | 40 | 40 | 40 | 31 |
| **Toplam** | **689** | **661** | **661** | **441** |

**HUD geçmişi yenilendiğinde** 2.1.13 henüz yazılmamış önceki görüntüden veri okuyabiliyordu. Son düzeltmeyle ilk kare, boyut değişimi ve sıfırlama sırasında bu okuma kaldırıldı. 555 normal karede değişim payı eski sürümle karşılaştırıldı. Diğer 134 karede yeni sürümün payı tam 1 olmalı. Beş boyutta hem `Changes` hem `Blocks` için önceki dokuya iki farklı desen yazıldığında da bu koşul sağlandı. Çıktı karşılaştırmasından kare çıkarılmadı.

[Hareket, birleştirme ve hata testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50130490235/job/154576187003) şu sonuçları verdi.

- **Hareket ve derinlik** için 1080p’de 205, 1440p ve 4K’da toplam 400 kare eşleşti. D3D12 hata ayıklama katmanı 1.822 gönderimde uyarı vermedi. 1080p grubunda GPU tabanlı doğrulama da açıktı. Bu, WARP üzerinde çalışan bir doğrulama modudur. Kılavuz testinde gerçek FidelityFX optik akışı ve F5 çalıştırılmadı. Test, bunların yerine sırasıyla bir akış benzetimi ve tampon temizleme işlemi kullandı.
- **Birleştirme** testinde 88 senaryoda üçer kare işlendi. 84 karede kopya, 120 karede hesaplama gölgelendiricisi ve 60 karede çizim kullanıldı. 1.584 kaynak durumu kontrolü geçti. 880 gönderimde uyarı yoktu. BGRA8 okuma hatası eski sürümde yeniden üretildi ve yeni sürümde görülmedi.
- **HUD korumasında** ton ve renk düzeltmeleri kapalıysa gereksiz renk dönüşümleri atlanıyor. `Changes` oluşturma hatası verildiğinde aynı karede `Blocks` devreye girdi. Koruma açık kaldı, başarısız yol tekrar denenmedi. Hem çalışma anında derlenen HLSL hem paketin kullandığı gömülü DXBC sınandı.

## Kare üretimi ve ayarlar

[XeFG kontrol mantığı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/5c1e4b990385f1450f6375293057fc6d44e22ce3/tests/lemmylevni2/xefg_rejection.py) 30×2, 36×4, 48×3 ve 72×2 yapılandırmalarında ayrı ayrı birer milyon kararlı kareyle sınandı. Kararlı bölümde ek çarpan ayarı veya duraklama kaydedilmedi. Kilit denetimi 142 korunan dosyayı doğruladı. Gecikme, VSync, kuyruk, FPS sınırı ve kare çarpanı ayarları değiştirilmedi. ASD bu pakete dahil edilmedi.

## Paket ve geri izleme

[Windows kurucu testlerinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50130490235/job/154587609169) temiz kurulum, onarım, kaldırma ve yayımlanan 2.1.13 ZIP’inden yükseltme dahil 142 kontrol geçti. x86 ve x64 yükseltmelerinde mevcut INI bayt düzeyinde korundu. İki sürüm arasında karşılaştırılan 2.468 dosyanın 2.455’i aynı kaldı. 13 dosya değişti. NR klasöründeki 2.088 dosya ve denetlenen üç kare üretimi kitaplığı (`amd_fidelityfx_framegeneration_dx12.dll`, `libxell.dll`, `libxess_fg.dll`) eşleşti. Yeniden derlenen `OpenFgRuntime.dll` değişen dosyalar arasındadır.

| Kayıt | Değer |
|---|---|
| Kaynak ve etiket | [`kaynak/2.1.14`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.14) ve [`lemmylevni-2.1.14`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/lemmylevni-2.1.14) |
| Commit | [`5c1e4b990385f1450f6375293057fc6d44e22ce3`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/5c1e4b990385f1450f6375293057fc6d44e22ce3) |
| Dosya | [Lemmylevni-2.1.14-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.14/Lemmylevni-2.1.14-Tam-Kurulum.zip) |
| Bayt | 416272166 |
| ZIP SHA-256 | `431bddc69c6a01097beed870a3718eb405c0fad4b15fa9d7b8c10380cbaea76f` |
| İçerik listesi SHA-256 | `db7df758bce45daa0a5f3c84d51ede6ed484ce8079fc039a05f4f4b63a46dc5f` |

[Yayın denetiminde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50136608554) aynı CI derlemeleri ve SHA-256 ile doğrulanan 2.1.13 paketi kullanıldı. Kurucu kontrolleri tekrarlandı. 1.605 ZIP girdisi, 1.604 dosyanın sağlama toplamı, CRC ve iki modelin eşitliği doğrulandı. Taslaktan ve yayın bağlantısından indirilen arşivler oluşturulan ZIP’le bayt bayt karşılaştırıldı.

**Açık kalanlar** arasında fiziksel kartta World at War ve Black Ops II ölçümleri bulunuyor. Ayrı [clang-format denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50130490317) başarısız. [2.1.13’teki](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49927390656) 19.795 biçimlendirme tanısına `PresentExperimental.h` içinde 28 tanı eklendi. Derleme ve paket denetimi bu iş akışından ayrı yürütüldü.

[İlk iki geliştirme turu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/5c1e4b990385f1450f6375293057fc6d44e22ce3/evidence/2.1.14/README.md) · [Mochizuki aktarım incelemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/5c1e4b990385f1450f6375293057fc6d44e22ce3/evidence/2.1.14/mochizuki-p1.md) · [Son HUD düzeltmesi ve ek testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/5c1e4b990385f1450f6375293057fc6d44e22ce3)

İlk iki turdaki 535 karelik kılavuz testi ve açık HUD bulgusu, son düzeltmeden önceki durumu anlatıyor. Bu sayfadaki sonuçlar yayımlanan commit’e aittir.
