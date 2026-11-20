# Bağımsız kod incelemesi

**Onaylandı. Açık bulgu yok.** İnceleme dört üretim başlığı ve beş test dosyası için geçerlidir. Taban commit `7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c`, birleşik diff SHA-256 `bb058c67589b3b2c8cfde994b66ab2b354868531e56e98b12e8ab16f12f2852f`. Dosya bazında kimlikler `independent-review-identity.json` içindedir.

## Sayfa sıfırlama

Dondurulmuş sürümde `ResetPage` tam yazım sırasında Model alanını Classic yapar. Eski `Updates` ayrı Optimized alanını yazmadığı için paketle gelen açık 1 ve açık kullanıcı 0 değeri korunur. İlk düzeltmenin varsayılan false değeri paketle gelen 1'i siliyordu. Son düzeltmede `ResetPage`, sayfanın varsayılanlarını uygularken geçerli Optimized tercihini önizlemeden kopyalar. `RenderMenu` bu önizlemeyi `Read()` ile oluşturur. Host bayraklarıyla uzlaştırılan tek alan Model'dir.

| Başlangıç girdisi | Dondurulmuş sürüm sonrası | İlk düzeltme sonrası | Son düzeltme sonrası |
| --- | --- | --- | --- |
| Paketle gelen açık 1 | 1 | 0 | 1 |
| Açık false | 0 | 0 | 0 |
| Yalnız Optimized model alias'ı | 0 | 0 | 1 |
| Tercih eksik, Small | 0 | 0 | 0 |

Dört durumda son model Classic'tir. Alias'ın örtük true değerini kanonik tam yazımda korumak dondurulmuş davranışı bilinçli olarak iyileştirir. Başarıda önce INI yayımlanır, sonra host sıfırlanır ve önizleme güncellenir. Yayım hatasında dört girdinin her birinde özgün INI baytları, önizleme ve host korunur. Üç sürümle çalıştırılan sıfırlama probunun çıkışları sırasıyla 0, 17 ve 0.

## Adlı profil ve karşılaştırma

- `ReadOptions` etkin tercihi mevcut ayrıştırıcıdan alır. Tam yazımda Model ve Optimized birlikte yayımlanır. Kısmi Model değişikliği de tercih değişmemiş olsa bile değeri yazar. İlgisiz kısmi düzenleme özgün alias baytlarını korur.
- Schema 1 eski belgede anahtar eksikse yükleme anındaki tercihi devralır. Açık false veya true geçerli tercihin üzerine yazılır. Testler dört geçerli boolean yazımı, bozuk veya yinelenen değerleri ve kısmi Experimental profilini kapsar.
- Test diskten Save/Parse ve üretim Capture/Prepare/PersistNetwork/Commit/undo yollarını kullanır. Lock/read/stage/publish hatalarında ve model/LUT ön kontrol hatasında önceki undo hedefi, INI ve host/LUT korunur. Başarılı yeniden deneme önceki tercihi ve host/LUT durumunu geri getirir.
- Karşılaştırma adaptörü yalnız Optimized değiştiğinde de eski isteği reddeder. INT4, RDNA3, ACO ve eksik Classic koşullarında saklanan tercih korunur. Uygun koşullar geri geldiğinde çağırıcı yeniden Optimized ağını seçer.

## Doğrulama

- Eski ve yeni derlemede aynı profil probunun SHA-256 değeri `9b601de32d408623a650f9860f7dd81d5ffc9bb2e3be1257e2965a3092f3351e`. Taban derleme 0, yürütme 17. Son derleme ve yürütme 0. Yeni sürümde başlangıç, yükleme ve geri almada çağırıcı ağı 3.
- Mevcut workflow'un kullandığı aday runner'da host 111/111 geçti. ImGui, host ve asset derlemeleri ile host ve asset çalıştırmaları 0 ile bitti. Kayıtlı 32 runner dosyası ile probun proje başlıklarının özetlerini bağımsız olarak yeniden hesapladım. Ayrı settings-store uyumluluk testi de geçti. `git diff --check` temiz.
- İnceleme Linux CPU kayıtları ve kontrollü Win32 I/O, model, cihaz ve LUT sınırlarıyla sınırlıdır. Eski UI okuyucusunun işlem öncesi okuma hatasında varsayılana dönmesi sürer. Windows, GPU veya oyun kabulü yapılmadı.
