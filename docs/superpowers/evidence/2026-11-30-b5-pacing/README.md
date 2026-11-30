# B5 — XeFG pacing seçeneği ve oturum envanteri

## Kanıt

Taban: `13618158c033429e921c77a0c854d4480dc97499`. Gerçek `PaceFrame` ve `Bypassed` gövdeleri, kontrollü QPC ile çalıştırıldı. Taban `off` için üç `WaitUntil`, üç paced frame ve on QPC okuması üretti: davranış RED. `auto`/`on` kontrol izi `1003600000,1007200000,1010800000` olarak korundu. Taban envanter testi yedi senaryoda log eksikliğini yakaladı; derleme başarılıydı.

## Değişiklik

`[FrameGen] LemmylevniXeFgPacing=auto|on|off`; varsayılan `auto`. `auto` ve `on` eski `ExtraPacing`, sağlayıcı uyumluluğu ve geçici bypass kapılarını korur. `on`, eski `ExtraPacing=false` tercihini zorla değiştirmez. Geçersiz değerler `auto` olur. `off`, pacing ve timestamp değişikliğini engeller; yerel sağlayıcı çağrıları aktarılır. Model/kalite/çözünürlük ve XeFGFlipQueue değişmez.

Oturum kimliği mevcut monoton `StreamlineInputGeneration` ile izlenir. Envanter mevcut Force State politikasından sonra, native XeLL yolunda kendi LimitFps işleminden sonra bir kez yazılır. Aynı adresteki yeni oturum da ayırt edilir. JSON yalnız okunur; bilinmeyen/bozuk değer `unknown` olarak belirtilir. XeLL için `native`, `sleep-enabled`, `markers-only`, `off` ayrımı vardır. Diğer alanlar patch durumu, MFG provider sahibi, dosyadaki latencyPacing, AntiLag2 etkinliği, Reflex etkinliği/cap bayrağı, FrameLimit hedefi ve TvCadence durumudur; hepsinin aynı anda CPU beklemesi yaptığı iddia edilmez. Yerel log lambda'sı sağlayıcı/API işlemlerini sarmalamaz.

## Test

İlk tam kabul başarısız oldu: yeni 10/10 vaka geçti; eski 4/6 grupları ortamın LeakSanitizer/ptrace kısıtına, 27. grup B1 cut-prefix alanlarını tanımlamayan eski submission fixture'ına takıldı. Bağımsız inceleme ayrıca ilk envanterin politika uygulanmadan yazıldığını buldu. Gerçek update ve XeLL/AntiLag2/Reflex etkinlik/setter gövdelerini çalıştıran iki yeni senaryo bu ilk adayda RED verdi; log sırası düzeltildi.

İkinci ve son kabul: **5/5 grup GREEN**, **12/12 yeni vaka GREEN**, eski kanonik **4/6/27 grupları GREEN**; 77.988 saniye. Üretim kaynakları koşu boyunca değişmedi. `off`: WaitUntil=0, paced=0, QPC okuması=0, native bypass=true. `auto` ve `on` tabanla aynı zaman izini verdi. Envanter dokuz senaryoda doğru; 600 tekrar boyunca ek satır yok, aynı adresteki yenilenme ve yeni sahipte birer yeni satır var, kullanıcı JSON baytları aynı. İlk çağrıda ForceDisable olan XeLL/AntiLag2 doğru kapalı durumla loglandı.

Canonical koşu, doğrulanmış taban ortamıyla aynı `ASAN_OPTIONS=detect_leaks=0` ve `LSAN_OPTIONS=detect_leaks=0` kullandı; AddressSanitizer ve UBSan davranış kontrolleri devam etti. Submission fixture yalnız F5 kapalı eski yollar için eksik tip/bildirim kazandı; beklenmeyen F5 prefix çağrısı hata üretir, mevcut on kısmi-submit/fence senaryosu değiştirilmedi. 4. gruptaki 140 pacing senaryosu/13.860 aralık kontrolü ve 6. gruptaki 144 özel Present aktarım denemesi geçti.

## Kabul

**TAMAM — yerel CPU kapsamı.** İkinci ve son madde kabulü GREEN; bağımsız ikinci incelemede Critical/Important açık bulgu yok. Tam 53 CPU grubu son temiz kaynakta D aşamasında koşulacak. Bu madde için native ürün derlemesi, Windows, fiziksel GPU veya oyun testi yapılmadı. Varsayılan pacing değiştirilmedi.
