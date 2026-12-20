# 2.2.1 · AMD MFG kontrolleri

AMD MFG bağlıyken OptiScaler'ın Kare Üretimi bölümünden 2× ile 6× arasında sabit çarpan veya DFG seçilebilir. Sağlayıcının ayrı Home menüsü, tuş taraması, kısayolları, ekran çizimi ve bu çizime ait shader derlemesi kaldırıldı. Eski sağlayıcının üretilen kareyi arka tampona kopyalama ve AMD zamanlama yolları korunuyor.

## Seçim ve sunum

Yeni seçim tek bir 32 bit değerle iletilir. OptiScaler hemen son isteği okuyabilir. Sağlayıcı ayarı bir sonraki geçerli proxy Present çağrısında uygular. İki çağrı arasında birden fazla değişiklik yapılırsa son istek geçerlidir. Fiilen kuyruğa giren son grubun çarpanı ayrı izlenir. Kayıt başlangıcındaki varsayılan 2× değeri bir ekran ölçümü sayılmaz.

| Alan | Bit | Değer |
|---|---|---|
| Üretim | 0–2 | 0 DFG, 2–6 sabit |
| VRR sınırı | 3–4 | 0 kapalı, 1 otomatik, 2 elle |
| Elle ekran hızı | 5–14 | 40–600 Hz |
| DFG hedefi | 15–24 | 40–600 FPS |
| DFG hedef seçimi | 25 | 0 otomatik, 1 elle |
| Ayrılmış | 26–31 | 0 |

`LemmyAmdGet221()` hazır olmayan sağlayıcıda 0 döndürür. `LemmyAmdSet221(unsigned)` geçerli isteğe 1, reddedilen isteğe 0 döndürür. İlgili alan elle ayarlanmadığında sıfır olarak gönderilen değerler 144 Hz ve 180 FPS olarak tamamlanır. Diğer geçersiz değerler önceki seçimi değiştirmez. `LemmyAmdMultiplier22()` son gönderilen grubu bildirmeye devam eder.

## Zamanlama ve kayıt

Temiz kurulumda sabit 2×, VRR sınırı kapalı ve DFG hedefi otomatiktir. **Otomatik DFG**, VRR sınırı kapalıysa ekran hızını ölçekleme hedefi olarak kullanır. Bu durumda kendi FPS sınırını uygulamaz. **Elle DFG hedefi** VRR kapalıyken de çıkış hızını sınırlar. Sağlayıcının eski `TargetBaseFps` ve `MLFG_TARGET_BASE_FPS` beklemesi kaldırıldı. Mevcut AMD kare aralığı düzenlemesi ve proxy Present sınırı korunur. Oyunun kendi sınırı veya başka bir harici sınırlayıcı ayrıca etkili olabilir.

Sağlayıcı `OptiScaler/AmdMfg/rdna3_mlfg.ini` içindeki mevcut `Settings` bölümünü kullanır. Bu dosyanın eski `AutoVrrCap` kodları 2 kapalı, 1 otomatik, 0 elle biçimindedir. Yeni arabirim bu değerleri dönüştürür. Değişiklikler mevcut 350 ms gecikmeli kayıt yoluna girer. Son bekleyen istek normal kapatma sırasında da kaydedilir. Dosya yazılamazsa kalıcılık doğrulanamaz. Ayarın kabul edildiği bilgisi GPU'nun istenen sayıda kare ürettiğini veya dosyanın diske yazıldığını kanıtlamaz.

## Yeniden üretilebilir sınamalar

Kaynak [MIT etiketli NoExcuse-FG 1.5.5.1](https://github.com/versodv/noexcuse-fg/tree/795c5c85e5bbc1c87328dd7a438d011c8e6ba51e) sürümüne sabitlenmiştir. Hazırlama betiği yalnızca temiz kopyayı kabul eder ve o kopyayı yerinde uyarlar.

```bash
export AMD22_SRC="$(mktemp -d)/amd221"
git -c core.autocrlf=false clone --branch v1.5.5.1 --depth 1 --single-branch https://github.com/versodv/noexcuse-fg.git "$AMD22_SRC"
python3 -I -B tools/amd-mfg/prepare.py "$AMD22_SRC"
python3 -I -B tests/lemmylevni2/provider221.py
python3 -I -B tests/lemmylevni2/cadence22.py
```

- Eski 2.2 sağlayıcısı yeni testte bağımsız `pollInput` yolunu içerdiği için reddedildi.
- Hazırlanan 2.2.1 kaynağında dışa aktarılan ayar işlevleri, gerçek DFG karar kodu ve kayıt işlevleri sahte saat, sunum ve INI hedefiyle derlendi. 32.768 mod, VRR ve alan birleşimi, iki bağımsız aralık taraması, 200.000 eşzamanlı yazma ve okuma adımı, 349/350 ms kayıt sınırı ve yeni sunum gelmeden kapanış geçti.
- Sentetik yükte DFG 2× → 6× → 5× geçişini yaptı. 849 ms'de yükselmedi, 850 ms eşiğinde yükseldi. Sabit çarpana dönüş ve manuel sınırın kaldırılması da doğrulandı.
- Değiştirilmemiş `cadence22.py` ile AMD kuyruk ve kapatma, XeFG ve OpenFG gerileme testleri geçti. Yerel derlemede ASan ve UBSan açıktı. Ortamın ptrace kısıtı nedeniyle LeakSanitizer yerelde kapatıldı.

Windows için `tools/amd-mfg/check_windows.py` yalıtılmış süreçlerde gerçek DLL dışa aktarımlarını ve ayar yüklemesini kontrol eder. Eksik çekirdek, geçersiz çekirdek, doğrulanmış çekirdek ve eski INI senaryoları ayrıdır. Linux kaynak sınamaları Windows'ta oyun, görüntü kalitesi, gecikme veya GPU performansı ölçmez.

## Ek karelerin komut listesi

Önceki sağlayıcı 48 komut yuvasından birini yeniden kullanırken 500 ms bekleme başarısız olsa bile ayırıcıyı sıfırlıyordu. Eski kodun seçilen üretim dalına yapılan 100.000 sahte zaman aşımının tamamında bu davranış görüldü.

Düzeltme, beklenen fence değeri doğrulanmadığında, aygıt kaybında veya liste hazırlığı başarısız olduğunda o grubun kalan ek karelerini iptal eder. İlk AMD sunumu ve gerçek karenin olağan sunum yolu korunur. Ek kopyası başarısız kare için Anti-Lag 2 işareti gönderilmez. GPU komutu yürütülüp ardından sinyal gönderilemediyse o yuva ancak sunum kuyruğunun tamamlandığını doğrulayan bir sonraki boşaltmadan sonra yeniden kullanılabilir. Hazır yuvaya yeni bekleme eklenmedi.

`provider221.py` gerçek komut ayırma, kopyalama ve ek sunum dallarını sahte DX12 arayüzleriyle çalıştırır. İki normal durum ve 12 hata senaryosu için 10.000'er grup sınandı. 140.000 grubun tamamı geçti. Denetimler olayın kurulamaması, süre aşımı, eski bildirimle uyanma, bekleme öncesi veya sonrası aygıt kaybı, ayırıcı ve liste sıfırlama hataları, kapanış ve sinyal hataları, arka tampon alınamaması, boyut değişimi ve görünmeyen pencereyi kapsar. Sayaç hâlâ üretim kuyruğuna kabul edilen grubu gösterir. Sonradan iptal edilen ek sunumlar için fiziksel ekran sayımı sağlamaz.

## Gerçek kare ile üretilen karenin sırası

Önceki kod, gerçek kare proxy dönmeden boş kuyrukta işlenmiş olsa bile dönüşte bir tekli kare kaydı bırakıyordu. Pencere örtüldüğünde gelen pozitif `DXGI_STATUS_OCCLUDED` kodu da kuyruğa tekli kayıt ekleyebiliyordu. Her 61 adımda bir bu iki durumu ayrı ayrı tetikleyen 100.000 adımlık CPU benzetimlerinde, her iki senaryoda da sonraki 98.360 grubun etiketleri kaydı. Bu sayı oyun içindeki görülme sıklığını ölçmez.

Artık yalnız `S_OK` ile tamamlanan, üretim yapılmayan çağrı tekli grup bildiriyor. Gerçek kare proxy dönüşünden önce işlenmişse sayaç yine 1 gösteriyor ve kuyruğa ikinci kayıt eklenmiyor. Mevcut kuyruk kilidi korunuyor. `cadence22.py` içinde dönüşten sonra işleme, dönüşten önce işleme, pencere örtülmesi ve hata için toplam 400.000 adım geçti. Önceki tekli kare beklerken yeni çağrı ve iki boyut değiştirme yolundan sonra 2× üretime dönüş ayrıca sınandı.
