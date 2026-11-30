# C1 — kullanıcı düzeltmesi sonrası kabul

Kullanıcı yeni talimatla 0002 adayını temel alıp `nrOnlyCap<4000u` koşulunu eklemeyi istedi. Önceki iki başarısız kabul ve geri alma tarihsel kanıt olarak korunur. Bu kayıt yeni, açıkça yetkilendirilmiş tasarım düzeltmesinin kabul döngüsüdür.

Üretim farkı: `nrOnlyCap` önce tanımlanır; `capNrOnly=!guides && chosenBudget<0 && nrOnlyCap<4000u`. 4000 ms'de capped yol kullanılmaz; classification ve wait grant tabandaki yola döner. Diğer C1 davranışı 0002 ile aynıdır. C4 korunmuştur.

Yeni RED: 2/12 başarılı, 10/12 beklenen başarısız. FG72/72, opt-in51/51 ve cap4000 3/3 taban karşılaştırması geçer.

Düzeltilmiş adayın ilk kabulü GREEN: **12/12 vaka, 126/126 karşılaştırma**. Bunlar FG72, opt-in51 ve cap4000 3 karşılaştırmasıdır. Cap4000-timeout ilk çağrıda tam4000ms, Timeout ve NR durması ister; ayrı parity testi bütün sonuç ve fence/event olay dizisini 1.1.3 ile karşılaştırır. Testlerin iki dosyası 0002 ile bayt düzeyinde aynıdır; beklentiler değiştirilmedi.

Bağımsız incelemede kritik/önemli kusur yok. Bu CPU replay kanıtıdır; Windows, fiziksel GPU, SDK veya oyun çalıştırılmadı. D aşaması son temiz kaynak üzerinde tekrar doğrular.
