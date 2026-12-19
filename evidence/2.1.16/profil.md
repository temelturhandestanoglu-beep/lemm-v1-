# Profil geçişi ve 10 bit SDR

## Karar

Yeni profilde ton ve renk eşleme kapalı kalır. 2.1.15 profilini yükleyen 2.1.16, menüde tek kaydırıcı gösterir ve kaydederken önceki sürümün ayrı değerlerini korur. 2.1.15’e geri dönülürse o sürüm kendi eski ayarlarını okuyabilir. Güncellemeden önce silinmiş değerler kurtarılamaz.

| Profil veya işlem | 8 bit SDR’de eşleme | 10 bit SDR’de eski ton ve renk sadakati |
|---|---|---|
| Yeni profil | Kapalı | Kapalı |
| Eski ton %30 ve renk %60, sahne seçenekleri kapalı | %60 | Ton %30 ve renk %60 |
| Yalnız eski siyah veya parlak renk koruması açık | %100 | Kapalı |
| 2.1.16 kaydırıcısı sıfır | Kapalı | Kapalı |
| 2.1.16 kaydırıcısı sıfırdan büyük | Yeni değeri kullanır | Varsa iki eski gücü ayrı ayrı kullanır |
| Menüden sıfırlayıp kaydetme | Kapalı | Kapalı |

Tablo uygun ve aynı ana ait kareler için geçerlidir. 8 bit düzeltme yükseltmesiz oyunlarla sınırlıdır. 10 bit desteği, tam aralıklı Rec.709 SDR çıkışında 2.1.15’in eski ton ve renk işlemine aittir. 10 bitte yeni eşleme, uyarlamalı siyah, parlak renk ve zamansal koruma çalışmaz. Çift yönlü Frame Reuse geç bir kare gösterebiliyorsa iki sürümden alınan renk düzeltmeleri de aynı karede atlanır. HDR10 kapsam dışındadır.

## Kayıt kuralları

- `LemmyLevelMatch` açıkça yazılmışsa sıfır dahil bu değer önceliklidir. Anahtar yoksa veya `auto` ise eski siyah ya da parlak renk açıksa eşleme %100, diğer durumlarda iki sadakat ayarının büyüğü olur.
- `LemmyAdaptiveBlack` açıkça seçildiğinde eski `LemmyGuardShadow` değerine üstün gelir. Kaydetme bu iki anahtarı, `LemmyLightColour`, `LemmyToneFidelity` ve `LemmyColourFidelity` değerlerini değiştirmez. Yeni profil için eski seçenekler üretilmez.
- Menüden sıfırlama, eski bir tercihin yeniden yüklenmesini önlemek için gerektiğinde açık sıfır kaydeder. Eski uygulamaya dönüldüğünde onun kendi ayarları geçerlidir. Tekrar 2.1.16’ya geçildiğinde kayıtlı sıfır önceliğini korur.
- Bir önceki adayda kaydedilen INI eski anahtarları zaten kaybettiyse 10 bit için farklı güçler tahmin edilmez. Geriye dönük uyumluluk yalnızca mevcut anahtarlara dayanır.

## Yerel doğrulama

| Denetim | Sonuç |
|---|---|
| `tests/lemmylevni2/case218.py` | 18 taşıma senaryosu geçti. Önceki adayda genişletilmiş test eski anahtarların silinmesini yakaladı. |
| `tests/lemmylevni2/profile_rollback216.py` | 1.728 yükleme ve kaydetme döngüsü geçti. İşlem sırası 2.1.15 → 2.1.16 → 2.1.15 → 2.1.16. |
| `tests/lemmylevni2/nr_menu218.py` | 42/42 menü kontrolü, tekrarlı sıfırlama ve etkilenmemesi gereken ayarlar geçti. |
| `arastirma/renk/sahne/sdr10_213.py --cpu` | 960 seçim ve uyarı denetimi, 10 bit renk alanı kısıtları, paketleme, alfa ve FP16 geçişleri geçti. |

Sürüm dönüş testi 2.1.15’in `263491d1` kaynaklarından ve güncel adaydan ilgili C++ alanlarını, okuma ve kaydetme bloklarını derler. Değerleri projenin sabitlediği SimpleIni `6048871e` ile metne yazıp yeniden okur. İki sadakat için dörder değer, üç anahtar için üçer durum ve dört işlem kullanılır. İşlemler dokunmadan kaydetme, bilinçli sıfır, menü sıfırlaması ve %24 seçimidir. Ayrıca hale, HUD ve XeFG çarpanının korunduğu sınanır.

Tam bir kaynak kopyasında `external/simpleini` alt modülü hazır olduğunda, aşağıdaki komutta yol olarak 2.1.15’in `OptiScaler` klasörü kullanılır.

```sh
python3 -B tests/lemmylevni2/profile_rollback216.py --legacy-config /path/to/2.1.15/OptiScaler
```

Yerel testler Linux’ta çalıştı. Adres ve tanımsız davranış denetimleri açık tutuldu. Ortamın işlem izleme kısıtı nedeniyle LeakSanitizer kapalıydı. Bu testlerde Windows kurucusu, tam uygulamanın dosya sistemi işlemleri, gerçek ekran kartı, oyun görüntüsü, FPS ve gecikme ölçülmedi.
