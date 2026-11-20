# Windows header makro düzeltmesi: bağımsız inceleme

**Karar: Onaylandı. Bulgu yok.** İncelenen değişiklik yalnız `OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h` dosyasında Windows başlığının dahil edilmesini çevreleyen altı satırdır. Kaynak tabanı `6a92b2ca48c6ad5cc97d84ef79fabbbdc650e739`; incelenen çalışma kopyası henüz commit edilmemiştir. İncelenen header SHA-256: `cd0d7221a4ebf52908f2a7cd7b2e764be369c479bf584781d5003d93d9c719bf`.

İnceleyen: `/root/storage_windows_native`. Uygulayan: `/root/optimized_profile_followup`. İnceleyen üretim kaynağını değiştirmedi; bağımsız derleme çıktıları yalnız `independent-review/` altında oluşturuldu.

## Neden ve düzeltme

RED kaydında gerçek `LemmylevniControls.cpp` derlemesi, `nr_fast.hpp` ve `LemmylevniControlsSettings.h` içindeki `std::min(...)` ifadelerinde duruyor. Derleyicinin genişletme notu, gerçek Windows SDK `minwindef.h:197` içindeki işlev benzeri `min` makrosunu gösteriyor. SDK'nın 190–200 aralığı, `NOMINMAX` tanımlı değilse `min` ve `max` makrolarını tanımlıyor. Bu, çalışma zamanında gözlenen bir oyun hatası değil, somut üretim derleme regresyonudur.

Yama mevcut `NOMINMAX` durumunu `push_macro` ile saklıyor; yalnız tanımlı değilse Windows include'u boyunca geçici olarak tanımlıyor ve `pop_macro` ile önceki durumu geri getiriyor. Böylece bu header Windows başlığını ilk kez dahil ettiğinde yeni `min`/`max` makroları sızmıyor. Önceden tanımlı `NOMINMAX` değeri veya çağıranın mevcut `min`/`max` makroları silinmiyor ya da yeniden tanımlanmıyor. `_WIN32` dışındaki yol değişmiyor.

Namespace içindeki resolver, path helper, binding, ABI ve diğer işlev gövdeleri tabanla byte düzeyinde aynı kaldı. Global derleme bayrağı eklenmedi; çağıran başlıklardaki `std::min` kullanımları gizlenmedi veya yeniden yazılmadı. Hâlihazırda Windows makroları taşıyan bir çağıranın tüm sonraki kaynaklarını otomatik olarak düzeltmek bu dar değişikliğin iddiası değildir.

## Kanıt incelemesi

| Derleme girdisi | RED | GREEN | Doğrulanan sınır |
|---|---:|---:|---|
| Gerçek `LemmylevniControls.cpp` | 1 | 0 | Üretimde başarısız olan TU'nun aynı gerçek SDK/bayraklarla derlenmesi |
| Storage header ilk include | 1 | 0 | Yeni `min`/`max` veya kalıcı `NOMINMAX` sızıntısı yok |
| Çağıran `NOMINMAX=0` | 0 | 0 | Tanımın varlığı ve sıfır değeri korunuyor |
| Windows başlığı önce dahil | 0 | 0 | Çağıranın mevcut Win32 `min`/`max` durumu korunuyor |
| Boş `NOMINMAX` ve özel `min`/`max` | 0 | 0 | Çağıranın boş ve işlev benzeri makro tanımları korunuyor |

Çıkışlar derleyici çıkış kodlarıdır. RED kaynak hash'leri `git show` ile taban commit nesnelerine karşı; GREEN kaynak hash'leri incelenen dosyalara karşı doğrulandı. Her probe CPP'si ve ham log, sonuç kayıtlarındaki SHA-256 değerleriyle eşleşti. Değişen tek üretim dosyası yukarıdaki header'dır.

Derleme sürücüsünü ve komutları okudum: başarısız tam core derlemesinin komutu kullanılıyor; yalnız checkout yolu, Windows harf-duyarsız include overlay'inin checkout yolu ve çıktı nesnesi yolu uyarlanıyor. `NOMINMAX` global derleyici tanımı veya platform API stub'ı eklenmiyor. Windows SDK'nın gerçek başlıkları ve MSVC hedefli clang kullanılıyor.

Bağımsız olarak gerçek `LemmylevniControls.cpp` komutunu yalnız çıktı nesnesi yolunu değiştirerek bir kez daha çalıştırdım. Çıkış **0**, derleyici logu **0 bayt**; üretim header hash'i önce/sonra aynı kaldı. Kayıt: `independent-review/COMPILE-RESULT.json`.

## Kabul kapsamı

Bu onay dar kaynak düzeltmesi ve derleme regresyonunun kapanması içindir. Tam birleşik kaynak üzerinde temiz core/NR/host/proxy derlemeleri, 13 adımlı CPU paketi, kurulum kontrolleri ve yeni native Windows filesystem denemesi root'un sonraki doğrulamasıdır. Bu inceleme bunlara başarı atfetmez. Windows işlem yürütmesi, fiziksel GPU, özel host/model yükleme ve oyun kararlılığı burada sınanmadı.
