# Windows WARP rapor üreticisi incelemesi

Kapsam `c3be7af..298a8d9`, entegre kaynak `d74cc6825cf955e591ee9cecd9303d3645c5414a`. Üç rapor dosyası incelendi. Entegre dosyalar `298a8d9` ile aynı.

**Gereksinim kararı — düzeltme gerekli.** Dondurulmuş simülasyon kimliği bağımsız kaynağa bağlanmalı. Hosted doğrulama kaydı kesin karşılaştırılmalı ve HTML sentetik kareyi açıkça tanımlamalı.

**Kod kalitesi kararı — düzeltme gerekli.** Yazma hatası çıktıyı yarım bırakıyor. CI bağlantısı yanlış depoya gidebiliyor.

## Bulgular

1. **P1 — Simülasyon revizyonu ve ağacı bağımsız dondurulmuş kaynağa bağlanmıyor.** `tests/game_simulation/report/build.py:353–366` restore edilen `payload-manifest.json` dosyasını tek referans olarak kullanıyor. `:379–383` içindeki `simulationCommit` ve `simulationTree` doğrudan bu dosyadan geliyor. Gerçek R1 restore edilmiş manifestinin bir kopyasında yalnız `source_commit` ve `source_tree` değiştirildiğinde gerçek dondurulmuş doğrulayıcı yüklendi ve profil denetimine ulaşıldı. Native oracle üretim tabanını denetliyor. Simülasyon revizyonu ve ağacı herhangi bir sonraki kontrolde kullanılmıyor. Restore edilmiş manifesti güvenilen yerel dondurulmuş manifestin tam baytlarıyla eşleştirin ve doğrulayıcı ile kaynak manifesti hash’lerini bu eşleştirmeye bağlayın.

2. **P2 — Hosted kayıt karşılaştırması `locallyRehashed` dışındaki bazı farklılıkları da kabul ediyor.** `tests/game_simulation/report/build.py:107–114` Python sözlük eşitliği kullanıyor. Odaklı yardımcı testte `physicalDisplayObserved` için `false`→`0`, grup sayısı için `1`→`true` ve PE boyutu için `121`→`121.0` aynı kayıt olarak geçti. Hosted `locallyRehashed=false` da kabul edildi. Bu workflow doğrulayıcıyı her iki PE dosyasının kaldığı yerde çalıştırıyor (`tests/game_simulation/native/run-native.ps1:49–60` ve `tests/game_simulation/ci/workflow.yml.in:55–61,72–77`). İki hosted PE bayrağını `true` olarak doğrulayın, yerel bayrakları ayrı saklayın ve kalan alanları JSON türlerini koruyarak tam karşılaştırın.

3. **P2 — Çıktının ikinci yazması başarısız olduğunda başarı özeti kalıyor.** `tests/game_simulation/report/build.py:397–401`, son hedef dizini oluşturup JSON’u HTML’den önce yazıyor. Birim deneyinde yalnız ikinci yazmaya `OSError` verildi ve son hedef dizininde `summary.json` kaldı. Aynı hedefle yeniden deneme de `:352` tarafından reddediliyor. Dosya çiftini geçici bir kardeş dizinde tamamlayıp tek adımda yayınlayın veya hata halinde kısmi çıktıyı kaldırın.

4. **P2 — Kare karşılaştırması tarayıcıda sentetik NGX çıktısı olduğunu açıklamıyor.** `tests/game_simulation/report/build.py:281–286` ve `tests/game_simulation/report/template.html:88–94,123–126` kareyi yalnız “ilk üretilen” olarak adlandırıyor ve WARP geri okumasıyla ilişkilendiriyor. WARP altyapısını belirtmek, test arka ucunun deterministik sahne ürettiğini açıklamıyor. Çifti “İlk sentetik kare” olarak adlandırıp test NGX arka ucunu aynı panelde belirtin. Bu, gerçek PPM göstermeye ve Daniel görüntü kalitesi izlenimini önlemeye ilişkin tasarım koşulunu görünür kılar.

5. **P2 — “GitHub Actions” bağlantısı kayıtlı depoya bağlı değil.** `tests/game_simulation/report/build.py:137–147,313–315`, URL’nin çalıştırma numarasını kontrol ediyor ve herhangi bir HTTPS host ile `owner/repo` yolunu kabul ediyor. R1 runner kaydında yalnız URL değiştirildiğinde aynı numaralı `https://example.net/wrong/other/actions/runs/44853682549` kabul edildi. Linki `github_repository` ve bilinen GitHub sunucusuyla eşleştirin. Başarısız eşleştirmede mevcut bağlantısız çalışma numarası kullanılabilir.

## Doğrulanan davranış ve sınırlar

- Gerçek R1 restore edilmiş kanıtı ve aynı koşunun dondurulmuş `verify.py` dosyasıyla CLI çıkışı `1` oldu, `pass=False, expected True` döndü ve çıktı dizini oluşmadı. Windows `game` süreci resize sırasında `2173` ile sonlandı. Soak başlamadı. Tam Windows kanıtıyla uçtan uca başarılı rapor üretimi henüz doğrulanamaz.
- R1’deki dört gerçek P3 dosyasının tamamı kanıt bildirimindeki boyut ve SHA-256 ile eşleşti. PNG dönüşümünden sonra her RGB kanal baytı P3 verisiyle karşılaştırıldı ve birebir eşleşti. Bu deney rapor yayımlamadı. Görüntü çiftleme grubu `chain`, `gen`, `frame` ve `mult` ile bağlıyor. Native oracle kabul edilen `game` profilinde 2×–6× çiftlerini sabit senaryo sırasıyla denetliyor.
- Kod incelemesinde gerçek `workUs`, ardışık `endUs` farkları ve iletilen görüntü Present süreleri ayrı kaynak alanlarından hesaplanıyor. Örnek sayısı, p50, p95, p99 ve maksimum tam örneklemden geliyor. Grafik 300’ü aşan gruplarda zaman diliminin gerçek maksimumunu ve zamanını koruyor. Hedef 50 ms alanı ve CPU zaman çizelgesinin sanal süresi ölçülmüş Windows sürelerinden ayrı. FPS çıkarımı bulunmuyor.
- HTML’de PNG’ler ve SVG gömülü. Statik incelemede otomatik ağ isteği üreten kaynak bulunmadı. Seçici ve şablon için önceki Node ve ayrıştırıcı sonuçları teslim notunda kayıtlı. Tarayıcı görsel kontrolü ortamın `EPERM` soket hatası nedeniyle açık. Masaüstü ve mobil yerleşim bu incelemede gözlemlenmedi.
