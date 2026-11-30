# B4 NR Present bekleme sınırı — geri alındı

**Terminal durum: `rolled_back`, 2/2 kabul denemesi. B4 ürün değişikliği uygulanmadı.**

İlk kabulde yeni 38 CPU vakası ve kanonik 7/21 grupları geçti; 17/18/34 fixture derlemeleri başarısızdı. Bağımsız inceleme ayrıca NR-only sınırının iki FG tamamlanma dalını değiştirdiğini gösterdi. Gerçek gövde kontrolü B3 kaynakta 300 ms bekleme / 4000 ms grant / stopped=false, ilk adayda 16 ms / 16 ms / stopped=true verdi. İlk aday reddedildi.

İkinci aday FG ayrımını korudu. Yeni **40/40 CPU vakası** (14 bekleme/politika,17 interop,9 gerçek Config round-trip) ve kanonik **7/17/18/21 grupları** geçti. Grup34 içindeki `test_fsr_admission_1472.py` fixture'ı B1'in `GuideReadLease`, `GuideReadQueue` ve `Guides.estimate` bağımlılıklarını tanımlamadığından derlenemedi. Grup34 tamamlanmadı. İkinci kabul başarısız olduğu için B4 tamamen geri alındı; üçüncü kabul veya ek ürün düzeltmesi yapılmadı.

## Geri alma kanıtı

- Taban: `123c68f9631def414f46061cf3fd54cbc78b9c31` (B3).
- 12 değiştirilmiş kaynak/fixture dosyası geri yüklendi; 3 yeni B4 testi ürün ağacından kaldırıldı.
- B3 ağacındaki **11907 tracked dosyanın tamamı**, mevcut gerçek baytlardan hesaplanan Git blob SHA-1 ile doğrulandı: **0 fark**.
- Bu commit yalnız karar/kanıt belgeleri içerir. Ürün kodu ve test fixture'ları B3 ile aynıdır.
- Reddedilen adayın 15 tam dosyası, yeniden uygulanabilir patch'i ve bütün günlükleri `/workspace/scratch/c18ac65890af/evidence/B4-rejected-candidate` ve `B4-acceptance-*` altında korunur. Aday D aşamasında yeniden uygulanmayacaktır.
- Aday patch SHA-256: `a3598eb034098e768d007b4c0d076b48374a8b69ce7b4c997663cb746dd2b071`.

## Kapsam

Bunlar gerçek üretim gövdelerinin kontrollü CPU sınırlarıyla testidir. Windows, sürücü, fiziksel GPU veya oyun çalıştırılmadı; ürün rolü derlenmedi ve tam53 CPU grubu koşulmadı. D3D11 giriş kopyası Wait11 ve resize beklemeleri B4'ün NR fence kapsamından ayrıdır.

FSR harness bağımlılıkları, ürün davranışını değiştirmeyen ayrı D test-fixture uyumluluğu çalışmasında değerlendirilebilir. Bu çalışma B4'ü yeniden uygulamaz veya üçüncü B4 kabulü oluşturmaz.
