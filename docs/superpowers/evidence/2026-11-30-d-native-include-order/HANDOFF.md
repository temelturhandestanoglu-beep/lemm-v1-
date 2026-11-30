# D — F5LegacyFlow include sırası, uygulanmamış dar yama

## Amaç ve kök neden

İlk gerçek temiz native koşuda F5LegacyFlow.cpp, Windows SDK `max(a,b)` makrosunun iki mevcut `std::numeric_limits<unsigned>::max()` ifadesini açması nedeniyle exit 1 verdi (4 tanı). Gerçek başarısız derleyici günlüğü ve argv bu dizinde kopyalandı.

Taban 13618158 dosyasında Config.h include'ı yoktur. B1'de gelen Config.h, F5LegacyFlow.h sonrasında ilk defa State → IFGFeature → FrameLifecycle başlıklarını bu TU'ya sokuyor. F5 başlıkları önce d3d12.h → windows.h açmış olduğundan Config.h → SysUtils.h içindeki mevcut NOMINMAX tanımı geç kalıyor. F5 kaynak birimi hem tabanda hem şimdiki projede PCH kullanmıyor; gerçek argv de NOMINMAX, PCH veya forced-include sağlamıyor. SysUtils.h ve iki hatalı lifecycle dosyası tabanla bayt aynıdır.

## Tek değişiklik

`D-native-include-order.patch`, mevcut `#include "../../Config.h"` satırını ilk include konumuna taşır. Böylece SysUtils.h mevcut WIN32_LEAN_AND_MEAN ve NOMINMAX tanımlarını ilk Windows.h çağrısından önce koyar. Global macro/flag, header gövdesi, runtime gövdesi, eşik, varsayılan veya B1 davranış değişikliği yoktur. Runtime gövdesinin önce/sonra SHA-256 değeri evidence.json içinde aynıdır.

Yama yalnız scratch dosyasıdır; ortak kaynak değiştirilmedi. Yama uygulanmadı; yeni compile, preprocess veya davranış testi çalıştırılmadı. GREEN iddiası yoktur. Mevcut başarısız üretim TU derlemesi gerçek RED kanıtıdır.

## Root için sonraki adımlar

1. İlk donmuş native koşunun dokuz tarifinin tamamlanmasını bekle ve ilk başarısız koşunun çıktısını koru.
2. Tek include sırası yamasını D derleme entegrasyonu kapsamında uygula ve ayrı commit al. B1'in kapanmış iki davranış kabul denemesini yeniden açma.
3. Yeni aynı commit üzerinde 53 CPU grubu, madde sonuçları ve teslim guard kapılarını doğrula.
4. Gereken ikinci ve son temiz native koşuyu gerçekten yeni çıktı/nesne dizininde çalıştır. İlk koşudan nesne/önbellek alma. Gerçek native deneme sayısını 2 olarak raporla; ilk temiz tek koşu hedefinin derleme hatası nedeniyle sağlanamadığını açıkça yaz.

## Kanıt sınırı

Bu not, mevcut derleyici tanılarıyla sabit kaynak/SDK include zincirinin salt okunur çözümlemesidir. Yamanın derleneceği henüz doğrulanmadı. Windows/GPU/oyun testi yapılmadı.
