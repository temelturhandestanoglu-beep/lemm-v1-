# Lemmylevni 2.3.6 doğrulama kayıtları

## NR dahil baskının kapsamı

Bu baskının 2.3.6 derleme revizyonu `SOURCE_REVISION.txt` dosyasında kayıtlıdır. Eklenen `nvngx_dlssnr.dll` 310.9.16.0 için boyut ve SHA-256, NVIDIA'nın resmî dosya envanteriyle karşılaştırıldı. PE sürüm kaydı ve NVIDIA Authenticode imzası da denetlendi. Bu denetimler dosyanın kimliğini doğrular. NeuralHub ile gerçek model çıkarımı veya RX 9070 XT üzerinde oyun/FPS deneyi yapılmadı.

Yeni paketin dosya farkı, mührü, kurulum işlemleri ve son ZIP bütünlüğü ayrı teslim kaydında tutulur. Aşağıdaki geçmiş CPU ve Windows/WARP kanıtları kendi özgün kaynak ve deney kapsamlarına aittir.

## Taşıyıcı yükleme düzeltmesinin doğrulanması

Üretim başlangıç kodunu ve FFX yönlendirmesini çalıştıran 52 CPU senaryosu ASan/UBSan ile geçti. Eski kod aynı testte oyunda görülen taşıyıcı yolu hatasını üretti. Bu senaryolardaki Windows ve NeuralHub sınırları taklittir.

[23 Kasım 2026 Windows testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45240185100), gerçek KernelBase yükleyicisi ve Ntdll kancasıyla çalıştırıldı. Kapsam dışındaki taşıyıcı isteği genel FFX modülüne, kapsam içindeki doğrulanmış tam yol özel taşıyıcıya yöneldi; farklı klasördeki aynı adlı DLL için normal yönlendirme korundu. Yüklenen dosyalar Windows modül yolu, dosya eşdeğerliği ve ayrı test exportlarıyla denetlendi. Test iki yerel örnek DLL kullanır; NeuralHub hostu, NR modeli veya fiziksel GPU çalıştırmaz.

## Daniel NR

| Deney | Gözlenen sonuç |
| --- | --- |
| NeuralHub 0.10.0-pre.1, model yüklenmeden, Windows/WARP | Gerçek hostun hedef taşıyıcıya yönelik public FFX kapsamı denetlendi. [Çalıştırma 45193884203](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45193884203) |
| Ürün arka ucu ve kontrollü public çağırıcı, Windows/WARP | Yabancı çerez ve kısmi kayıt reddi, BGRA → RGBA16F dönüşümü, asıl kaynakla ısınma, değiştirilmiş kaynakta tam GPU byte karşılaştırması ve iki D3D12 kuyruğunun iki yönde sırası geçti. [İlk ürün deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45214479638/job/137831793372) |
| Aynı deneyde kayıt iptali ve yeni bağlam | Gönderilmeyen kayıt atıldıktan sonra yeni bağlam nesli ve bekleme süresi sınandı. [İkinci ürün deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45215105644/job/137834013837) |
| ABI 2 ile değiştirilmiş kaynağı sunan public çağırıcının kimliği | Yabancı modüle atfedilen kopya reddedildi. Kayıt iptali ve GPU byte denetimi geçti. Bu deneyin kaynak listesi SHA-256 `19c5b40a6faf55994e0d05050359f2181208f20653b974d3d1f622c343888aff`. [Üçüncü ürün deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45215671307/job/137836018650) |

Ürün arka ucu deneylerinde kontrollü bir public çağırıcı kullanıldı. Gerçek kullanıcı modeliyle NeuralHub çıkarımı, model geçiş sayısı, fiziksel AMD kartında oyun görüntüsü ve oyun FPS'si ölçülmedi. Bir kaynağın kayda alınması, gönderim fence'inin tamamlanması ve monitörde görünmesi farklı gözlemlerdir.

## F5 ve kare üretimi

- Üç Trust shader çeşidi için yazılım Vulkan üzerinde 48 karşılaştırma çalıştı. 42 işlevsel testte R8 maske ve güvensizlik sayacı eşleşti. Altı sayaç testinde, 31×19 örneğinde ve iki ardışık gerçek derinlik bulunmadığında her çeşitte kaynak düzeyindeki derinlik okumaları 7.090'dan sıfıra indi. İki gerçek derinlik mevcutken 7.090 okuma ve çıktı korundu. Bu sayı sürücü belleği trafiği veya kare süresi ölçümü değildir.
- F5'in native ANR/Daniel reset yolu 16/16 kontrollü senaryoyu geçti. Sınırlı güven kaybında sırasıyla düşük güven, toparlanma, doğrulanmış hazır ve olağan hazır karelerin reset dizisi `1110` iken `1100` oldu. Kesme, eksik veya eski örnek, yanlış sahiplik, gönderim ve onay hatalarında koruma sürüyor. Gerçek oyunda kazanılan kare sayısı ölçülmedi.
- XeFG grup sayısı ve bildirim sahipliği testinde 25/25 senaryo geçti. AntiLag2 kare türünü ayrıca karşılaştıran altı senaryonun dördünde bilinen sıra uyuşmazlığı yeniden üretildi. Özgün ve üretilmiş karelerin türü, gruptaki toplam ile tek başına belirlenemiyor.

## Teslim kimliği

`SOURCE_REVISION.txt` dondurulmuş ürün revizyonunu gösterir. `BUILD-INFO.json` ve `installer/release-manifest.json` paket ve bileşen kimliklerini, `TEST-SONUCLARI.json` son kaynak üzerinde çalıştırılan CPU komutlarının sonuçlarını içerir. Komutlar, çıkış kodları ve kaydedilen dosya özetleri `evidence/2.3.6/` altındadır. Kurulum, yükseltme, onarım, geri alma, kaldırma ve kullanıcı dosyası korumasına ilişkin sonuçlar ayrı teslim doğrulamasında bulunur. Yukarıdaki Windows deneylerinin her biri bağlantısındaki kaynak listesiyle sınırlıdır.
