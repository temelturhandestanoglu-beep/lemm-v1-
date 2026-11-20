# Windows başlığı makro regresyonu

## Kaynak ve neden

Temel kaynak `6a92b2ca48c6ad5cc97d84ef79fabbbdc650e739`. Dondurulmuş `lemmylevni-storage-roots` ağacı değiştirilmedi. Çalışma ağacı `lemmylevni-storage-winheaders`, branch `stabilization/storage-winheaders-20`.

Tam core derlemesinde 279 çeviri biriminden LemmylevniControls.cpp başarısız oldu. Yeni MochizukiStorageRoots.h, kontrol başlıklarından önce windows.h eklediği için Windows SDK minwindef.h, min/max makrolarını tanımladı. nr_fast.hpp ve LemmylevniControlsSettings.h içindeki std::min çağrıları makro genişletmesine uğradı. Aynı gerçek Windows derleyici komutunun yeniden çalıştırılması iki hatayı aynen gösterdi.

## Dar düzeltme

Tek üretim dosyasında altı satır eklendi. Windows include çevresinde NOMINMAX önce push_macro ile saklanıyor; yalnız önceden tanımlı değilse geçici tanımlanıyor; windows.h sonrası pop_macro ile önceki durumu geri geliyor. Mevcut min/max makroları veya NOMINMAX değeri değiştirilmedi. Global derleme bayrağı, toolchain, ABI, hash/model doğrulaması, runtime kök davranışı ve workflow değişmedi.

## Gerçek Windows SDK derleme kanıtı

`replay_windows_headers.py` kayıtlı başarısız TU komutunu kullanır. Yalnız checkout, çıktı nesnesi ve Windows case-overlay yolları yeni ağaca/kanıt klasörüne yönlendirilir. Platform API veya Windows başlık taklidi yoktur.

| Durum | Düzeltme öncesi | Düzeltme sonrası |
|---|---:|---:|
| Gerçek LemmylevniControls.cpp TU | 1 | 0 |
| Depolama başlığı ilk, makrolar önceden yok | 1 | 0 |
| Çağıran NOMINMAX=0 vermiş | 0 | 0 |
| Windows.h daha önce dahil edilmiş | 0 | 0 |
| Çağıranın boş NOMINMAX ve özel min/max makroları var | 0 | 0 |

Çıkışlar derleyici çıkış kodlarıdır. Başarılı sonuçlar x64 Windows COFF nesne dosyalarıdır. RED/GREEN driver, derleyici, SDK başlıkları, probe kaynakları ve komut seçenekleri aynı; yalnız üretim başlığı değişti. Kaynak ve çıktı hashleri results.json dosyalarında.

Bu tur yalnız bir gerçek üretim TU'sunu ve dört başlık ortamını derledi. Windows programı veya oyun/GPU çalıştırılmadı; tam yeniden derleme, paket kapısı ve bağımsız inceleme parent tarafından tamamlanır. Yeni sahte CPU testi eklenmedi; mevcut tam clean core PE kapısı bu regresyonu kalıcı olarak yakalar.
