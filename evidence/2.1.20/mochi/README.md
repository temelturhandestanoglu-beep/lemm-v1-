# Mochizuki v0.1.2-alpha-hotfix ve Lemmylevni 2.1.20

[26 Aralık 2026 hotfix’i](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/releases/v0.1.2-alpha-hotfix)
`abefa733b86ade1a494f1a1d333a01c81adf4720` ile [önceki sürüm](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/commit/561258f55ab1e220933597a01c2b7dd179d35269)
arasında [22 dosya](hotfix.tsv) değişti. Liste önceki Git nesnesini, yeni nesneyi ve yolu içeriyor.
Bir dosya ortak GPU kodunda, 13 dosya Windows PE tarafında, sekiz dosya Linux PE tarafında.
Model ağırlıkları, shader ve ağ tanımları bu düzeltmede değişmedi. Ayrıntılar [kaynak kaydında](../../../third_party/mochizuki/UPSTREAM.md).

## Oyuncu paketinde karşılığı

| Alan | Uygulama | Denetim |
|---|---|---|
| GPU işinin bitmesi | Yeni `nr_gpu_completion.hpp` kullanılıyor. Yerel kuyruk doğrulaması korunuyor. Aygıt kaybı tamamlanma sinyali sayılmıyor. Bekleyen referanslar ve eski aygıtın ACO kaydı bırakılıyor. | `gpu_hotfix220.py`, `mochizuki011_gpu_completion.cpp`, `visual220.py` |
| DX11 kopyası | Kopya sırasında oyunun koşullu çizimi geçici olarak kaldırılıp önceki koşul ve değeri geri veriliyor. | `hot_capture220.py`, `present212_warp.cpp` |
| Hareket ve derinlik | Geçersiz boyut, uyumsuz alt kaynak ve desteklenmeyen kaydırılmış bölgede yanlış kılavuz kullanılmıyor. Başarısız değerlendirme önceki karenin verisini taşımıyor. Başka kuyruktaki kopya için mevcut tamamlanma bağı denetleniyor. | `input217.py`, `hot_capture220.py` |
| 10 bit SDR ve üretilmiş kare | Renk bilgisi doğru zincir ve biçimle eşleştiriliyor. 10 bit SDR işlemi için doğrulanmış tam aralıklı Rec.709 gerekiyor. Üretilmiş karede mevcut NR etkinlik göstergesinin süre koruması kontrol ediliyor. | `sdr10_213.py`, `nr_control220.py`, `nr_menu218.py` |
| DX12 menüsü | Doğrudan komut kuyruğu, zincir ve aygıt ilişkisi doğrulanıyor. ResizeBuffers1 başarısızsa eski kuyruk kalıyor. Dönüşümlü kuyruklarda menü çizimi atlanıyor. Bu karar NR ve ekran kopyasından sonra alınıyor. | `nr_control220.py`, `smooth_lock.py`, `timing_review217.py` |

## Ayrı doğrulanan bileşenler

`mochizuki-kaynak` işi GitLab ağacını, önceki kaydı ve dosya farklarını doğrular. Özgün x86 ve x64 Windows derlemelerinde GE-Proton11-20 ve DXVK `104cf5c72` aranır.
Bu derlemeler geliştirici testleri içindir. Oyuncu paketinde 32 bit DX9 oyunları mevcut Lemmylevni köprüsünden geçer. Aynı dosya adındaki ikinci bir `d3d9.dll` kurulmaz.
Mochizuki'nin ayrı NR Control ve D3D12 Direct uygulaması, ReShade eklentisi ve Wine katmanı Lemmylevni'nin bu çalışma yolunda yoktur. Direct'e özgü kullanılmayan tampon da burada bulunmaz.

Paket doğrulaması çalışma zamanı DLL'sinde hotfix kimliği arar. Kaynak ve yazılım testleri gerçek oyundaki FPS, gecikme, VRAM eğrisi veya CoD'daki geçici NR kesintisini tek başına doğrulamaz.
Önceki F5 geçici efekt filtresi kapalı kalır. Bu çalışma dalı yalnız test paketi üretir.
