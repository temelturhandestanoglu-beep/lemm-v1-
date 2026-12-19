# Profil geçişi ve 10 bit SDR

## Karar

Yeni ton ve renk eşleme ilk kurulumda ve 2.1.15’ten yükseltmede kapalı kalır. Mevcut ton, renk, siyah ve parlak alan tercihleri kendi değerleriyle çalışır. Kullanıcı kaydırıcıyı hareket ettirirse yeni eşleme devreye girer. Önceki düzeltmeleri yeni eşlemeyi açmadan kapatmak için yalnız bu profillerde görünen **Eski renk düzeltmelerini kapat** düğmesi kullanılır. 2.1.15’e dönülürse o sürüm kendi eski ayarlarını okuyabilir.

| Profil veya işlem | 8 bit SDR’de ton ve renk | 10 bit SDR’de ton ve renk |
|---|---|---|
| Yeni profil | Kapalı | Kapalı |
| Eski ton %30 ve renk %60, sahne seçenekleri kapalı | Ton %30 ve renk %60 | Ton %30 ve renk %60 |
| Yalnız eski siyah veya parlak renk koruması açık | Seçili eski koruma | Kapalı |
| Eski düzeltmeler düğmeyle kapatıldı veya açıkça sıfır kaydedildi | Kapalı | Kapalı |
| 2.1.16 kaydırıcısı elle sıfırdan büyük bir değere ayarlandı | Yeni değeri kullanır | Yeni eşleme, seçilen güçte |
| Menüden sıfırlayıp kaydetme | Kapalı | Kapalı |

Tablo, NR çıktısıyla kaynak görüntünün eşleştiği kareler için geçerlidir. Yeni eşleme yükseltmesiz oyunlarda çalışır. 10 bit çıkışta ekran zincirinin tam aralıklı Rec.709 SDR (gama 2,2) bildirmesi gerekir. Renk uzayı doğrulanmamışsa yeni 10 bit eşleme bekler. HDR10, sınırlı aralıklı RGB ve doğrusal kaynak kodlaması kapsam dışındadır. Uyarlamalı siyah, parlak renk ve zamansal koruma 10 bitte çalışmaz.

Yeni eşleme, 8 veya 10 bit çıkış kodları üzerinden her RGB kanalına tek bir sabit düzeltme hesaplar. Örneğin kırmızı kanalda tüm pikseller kaynaktan daha koyuysa ve en küçük fark üç kodsa %100’de her piksele üç kod eklenir. Kaynakla aynı değerde veya daha açık tek bir piksel varsa kırmızı kanal değişmez. Yeşil ve mavi kendi değerlerine göre hesaplanır. Bu nedenle %100’de bile görünür değişim olmayabilir.

Kare yeniden kullanımı önceki bir NR karesini gösterebilir. Bu durumda geçerli oyun karesini renk referansı olarak kullanmak hareketli kenarları bozabilir. Yeni eşleme, çift yönlü modlarda yalnız doğru kaynak doğrulanırsa devam eder. Gecikmiş karede eski profil düzeltmeleri bekler. Uygulama yeni ayarı kabul etmemişse önceki mod hâlâ etkin olabilir. Bu durumda yalnız menüde seçili moda bakılarak geçerli kareyle eşleme yapılmaz. Menü, eksik referans veya uyumsuz renk alanı varsa bunu belirtir.

## Kayıt kuralları

- `LemmyLevelMatch` açıkça yazılmışsa sıfır dahil bu değer önceliklidir. Anahtar yoksa veya `auto` ise 2.1.15’in geçerli tercihleri ayrı ayrı uygulanır. Yeni güç bu değerlerden türetilmez.
- Eski profili açmak veya başka bir ayarı kaydetmek yeni eşlemeyi etkinleştirmez. Kaydırıcı değiştirilene veya eski ayarlar kapatılana kadar kayıtlı eşleme tercihi `auto` kalır. Bu sırada kaydırıcıda görünen %0 yalnız yeni eşlemenin kapalı olduğunu gösterir.
- Önceki bir geliştirme paketinin zaten sayısal olarak kaydettiği değerler, elle seçilmiş değerlerden ayırt edilemez. Sayısal kayıt önceliklidir. Eski anahtarlar duruyorsa `auto` seçimi onlara geri döner.
- `LemmyAdaptiveBlack` açıkça seçildiğinde eski `LemmyGuardShadow` değerine üstün gelir. Kaydetme bu iki anahtarı, `LemmyLightColour`, `LemmyToneFidelity` ve `LemmyColourFidelity` değerlerini değiştirmez. Yeni profil için eski seçenekler üretilmez.
- Menüden sıfırlama, eski bir tercihin yeniden yüklenmesini önlemek için gerektiğinde açık sıfır kaydeder. Eski uygulamaya dönüldüğünde onun kendi ayarları geçerlidir. Tekrar 2.1.16’ya geçildiğinde kayıtlı sıfır önceliğini korur.
- Bir önceki adayda kaydedilen INI eski anahtarları zaten kaybettiyse 10 bit için farklı güçler tahmin edilmez. Geriye dönük uyumluluk yalnızca mevcut anahtarlara dayanır.

## Yerel doğrulama

| Denetim | Sonuç |
|---|---|
| `tests/lemmylevni2/case218.py` | 20 taşıma senaryosu geçti. Aynı yüzdenin eski ayarlardan gelmesi ve elle seçilmesi ayrı sınandı. |
| `tests/lemmylevni2/profile_rollback216.py` | 2.160 yükleme ve kaydetme döngüsü geçti. İşlem sırası 2.1.15 → 2.1.16 → 2.1.15 → 2.1.16 ve bir kez daha kaydedip açma. |
| `tests/lemmylevni2/nr_menu218.py` | 42/42 temel menü kontrolü, tekrarlı sıfırlama, eski profil uyarısı, renk uzayı ve gecikmiş kare uyarıları geçti. |
| `arastirma/renk/sahne/routes.cpp` | 15.360 yol seçimi, yükseltici ve gecikmiş kaynak uygunluğu geçti. |
| `arastirma/renk/sahne/sdr10_213.py --cpu` | 245.760 ayar ve uyarı birleşimi, kaynak kodlaması, 10 bit renk alanı kısıtları, paketleme, alfa ve FP16 geçişleri geçti. |

Sürüm dönüş testi 2.1.15’in `263491d1` kaynaklarından ve güncel adaydan ilgili C++ alanlarını, okuma ve kaydetme bloklarını derler. Değerleri projenin sabitlediği SimpleIni `6048871e` ile metne yazıp yeniden okur. İki sadakat için dörder değer, üç anahtar için üçer durum ve beş işlem kullanılır. İşlemler dokunmadan kaydetme, bilinçli sıfır, menü sıfırlaması, %24 ve %100 seçimidir. Ayrıca hale, HUD ve XeFG çarpanının korunduğu sınanır.

Tam bir kaynak kopyasında `external/simpleini` alt modülü hazır olduğunda, aşağıdaki komutta yol olarak 2.1.15’in `OptiScaler` klasörü kullanılır.

```sh
python3 -B tests/lemmylevni2/profile_rollback216.py --legacy-config /path/to/2.1.15/OptiScaler
```

Yerel testler Linux’ta çalıştı. Adres ve tanımsız davranış denetimleri açık tutuldu. Ortamın işlem izleme kısıtı nedeniyle LeakSanitizer kapalıydı. Bu testlerde Windows kurucusu, tam uygulamanın dosya sistemi işlemleri, gerçek ekran kartı, oyun görüntüsü, FPS ve gecikme ölçülmedi.
