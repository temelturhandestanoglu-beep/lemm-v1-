# 2.2.1 · Yerel Vulkan'da eski oyun profili

AMD MFG'nin eski oyun profili D3D12 bağlantısı kurulana kadar içeride FSRFG çıkışını kullanıyor. Yerel Vulkan'da XeFG'ye geçiş ise ilk sunumda yapılıyor. Önceki kod Vulkan aygıtı oluşturulurken FSRFG çıkışını görüp yerel FSR FG sağlayıcısını da seçebiliyordu. Böylece oyun ilk kareyi sunmadan önce Vulkan kuyrukları ve sunum zinciri için bir sağlayıcı, ilk sunumda ise XeFG seçilmiş oluyordu.

`NativeFsrFgRequested` artık AMD'nin son görüntü isteğini Vulkan FSR FG seçiminden ayırıyor. Bu istekte FSR FG için Vulkan sürümü yükseltilmiyor ve yerel sağlayıcı oluşturulmuyor. İlk sunumda mevcut XeFG'ye dönüş kararı korunuyor. DXVK ve vkd3d-proton üzerinden gelen DXGI çağrılarının çıkışı Vulkan'dan değiştirilmiyor. Standart FSR FG, XeFG, OpenFG, DLSS-G ve yeniden izdüşüm seçimleri aynı kalıyor.

## Sınama

```bash
ASAN_OPTIONS=detect_leaks=0 python3 -I -B tests/lemmylevni2/vk221.py
```

Test, üretim kodundaki çağıran modül denetimini, Vulkan sürüm seçimini, aygıt oluşturma koşulunu, sağlayıcı seçimini ve ilk sunumda geri dönüş kararını C++20 ile derler. Denetim grubunda yalnız yeni koşulu kaldırır. Yerel oyun ve beş DXGI modül adı, yedi çıkış durumu, SDK ve sürücü bulunabilirliği dahil 32 aygıt birleşimi, ayrıca altı Vulkan sürüm isteği sınandı.

| Koşul | Profil | Sürüm denetimi | Yerel FSR FG ile XeFG'nin aynı oturumda seçilmesi |
|---|---:|---:|---:|
| Düzeltme öncesi | 1.344 | 8.064 | 3 |
| Düzeltme sonrası | 1.344 | 8.064 | 0 |

İlk üç çakışma yalnız SDK, yalnız sürücü ve ikisinin birlikte bulunduğu durumlarda görüldü. Linux'ta ASan ve UBSan açık, sızıntı taraması kapalıydı. Vulkan aygıtı ve sürücü çağrıları CPU üzerinde taklit edildi. Gerçek Vulkan sunumu ve ekran kartı performansı ölçülmedi.
