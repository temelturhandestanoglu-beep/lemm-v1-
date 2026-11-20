# Mochizuki depolama kökleri · bağımsız son inceleme

**Karar** Dondurulan 19 dosyayı depolama değişikliğinin entegrasyonu için onaylıyorum. Önceki incelemede açık kalan DLL yükleme sırası düzeltildi. Açık bulgu kalmadı.

## Yükleyici sonucu

LmxxfBackend.cpp satır 390–397, kurucudan gelen dizinin mutlak olduğunu, seçili köklerin kullanılabilirliğini ve dizinin gerçek host modülüyle eşleşmesini kontrol ediyor. Kontrolün yeri hem önbellekteki runtime için erken dönüşten hem de LoadLibraryW çağrısından önce. Uyuşmazlık SessionStartFailed üzerinden beklemeye giriyor. Yükleyicinin döndürdüğü modülün yolunu ayrıca karşılaştıran kod, GetProcAddress çağrısından önce çalışıyor.

Önceki bulguyu gösteren bağımsız probu değiştirmeden yeniden derleyip çalıştırdım. Derleme ve test çıkışları 0. Aşağıdaki çağrı sayıları sentetik Win32 geri çağrılarından ölçüldü.

| Durum | LoadLibrary | GetProcAddress | GetApi / GetFeatures / GetControlDefaults | FreeLibrary | Sonuç |
|---|---:|---:|---|---:|---|
| Eski MAX_PATH sorgusundan gelen yanlış üst dizin | 0 | 0 | 0 / 0 / 0 | 0 | Yüklemeden önce reddedildi |
| Göreli dizin | 0 | 0 | 0 / 0 / 0 | 0 | Yüklemeden önce reddedildi |
| Gerçek host modül dizini | 1 | 6 | 1 / 1 / 1 | 0 | Kabul edildi |
| Yükleyicinin döndürdüğü modül yolu farklı | 1 | 0 | 0 / 0 / 0 | 1 | Modül serbest bırakıldı |

Önceki sürüm ilk iki durumda DLL'i yükleyip üç API'yi de çağırıyordu. Bu sürüm için kalıcı CI testinin raporu dört durumun da geçtiğini gösteriyor. İki ret durumunda 2 saniye dolmadan yeniden deneme yapılmadığı, sonraki ret için 4 saniye beklendiği denetleniyor. İş akışı testi mevcut depolama adımında çalıştırıyor.

## Önceki incelemenin devamlılığı

Önceki dondurmaya göre değişen dosyalar LmxxfBackend.cpp, test iş akışı ve yeni yükleyici testidir. İlk incelemede kapatılan sürücü kökü, uzun modül/EXE yolları, geçersiz kökün onarımı, veri dizini değiştirilince günlüğün ve marker temizliğinin durması, ACO geri denemesi ve menü sonucunun korunması bu düzeltmede değişmedi.

23 depolama senaryosunun ve profil testinin derlemeye giren C++ girdilerini yeniden ürettim. İki girdi de önceki çıktılarla bayt düzeyinde aynı. Depolama için 119, host/profil için 111 başarılı koşul ve başarılı varlık testi önceki çalıştırmaya ait. Bu son turda bağımsız olarak yeniden çalıştırılan test dört durumlu yükleyici probudur. Varlık doğrulama kodu ve bölünmüş dizinlerde gerçek SHA-256 kullanan DLL fixture testi önceki incelemedeki dosya özetlerine sahip.

## İnceleme kimliği ve kapsamı

Taban a7629f2a347b798b859a03c217f78bda9efd4131. Kaynak manifestinin SHA-256 değeri 2346c94039bf63705a0653ff0f0405f5480fa05061b7be5aea3a3b90c3f5c8cb. Manifestteki 19 dosya, Git çalışma ağacındaki değişiklik kümesi ve rapor referanslarının özetleri doğrulandı. Önceki onaysız inceleme FINAL-REVIEW-before-loader-fix.md ile FINAL-REVIEW-IDENTITY-before-loader-fix.json içinde korunuyor. Düzeltme öncesi ve sonrası yükleme kanıtları loader-closure-red ve loader-closure-green altında.

Onay bu depolama dalındaki kaynak ve CPU testleri içindir. Gerçek Windows yükleyicisi, oyun, GPU, özel model, entegre PE ve kurulum paketi ayrı doğrulama gerektirir. Bu incelemede üretim kodu, testler ve iş akışı değiştirilmedi.
