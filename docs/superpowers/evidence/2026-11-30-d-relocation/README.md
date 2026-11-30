# D — taşınan kanıt doğrulaması

Son bağımsız inceleme, ilk teslim tarifi dondurulduktan sonra bir yol bağlama hatası buldu. `assemble`, CPU ve madde kanıtlarını teslim klasörüne aynı baytlarla kopyalıyordu; `archive` ise kaydedilmiş argv ve iç log yollarını kopyanın yeni mutlak yolu ile karşılaştırıyordu. Özellikle C2/C3 logları ve C4 referans yolu doğru kopya olsa da reddedilecekti.

İlk temiz CPU/madde koşuları (`4cc140bccad93cb41ae7aa014d390b3969ff13e4`) bu inceleme üzerine çıkış130 ile kesildi. Tam kabul sayılmaz; kısmi çıktıları silinmedi. Native derleme başlamamıştı. Ürün kodu ve C1–C4 kabulü değişmedi.

## RED → GREEN

Yeni taşıma sınırı testleri gerçek tarihsel rapor/log/fragment dosyalarını izole özgün klasörlere, ardından ayrı kopya köklerine taşıdı. Özgün izole klasör silindikten sonra eski doğrulayıcı RED verdi (bir failure ve beş yol sub-error). Güncel **36/36 boundary testi GREEN**; gerçek 53 CPU script/log/receipt kopyası ve C1/C2/C3/C4'ün altı sonuç biçimi yalnız kopyadan doğrulanır. Kopyalanan dosya hash'leri korunur. Bu kapı testidir; yeni tam ürün regresyonunun yerine geçmez.

Raporlarda özgün `execution_root` ve `source_root` kaydedilir; argv özgün kimliğiyle doğrulanır. Dosya erişimleri güvenli göreli ek üzerinden güncel kopyaya yapılır. Özgün dosyalara fallback yapılmaz. Dışarı kaçan, bağ içeren veya hash'i değişmiş kanıt reddedilir. C4 referansının kimliği özgün köke, boyut/hash/bayt karşılaştırması kopya köküne bağlıdır. Dxc/ICD dosyaları koşu öncesi/sonrası doğrulanıp hash bağlı `tool-identities.json` kaydında korunur; paket doğrulaması eski araç dosyasını açmaz.

Build kanıtlarının mevcut v113 taşıma yolu aynı hatayı içermediği için değiştirilmedi. Yeni son koşu ayrı `final2-cpu` / `final2-items` dizinlerinde, bu düzeltmeyi içeren temiz commit üzerinde yapılacaktır.
