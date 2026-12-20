# 2.2 · Kare süreleri, bellek ve FG kesintileri

## Çarpanla değişen takılmaları bulma

[PresentMon kayıt adımları](../2.1.17/display.md) geçerlidir. [display217.py](../../tools/display217.py) sürücüye ve oyuna dokunmadan yerel CSV dosyasını okur. Yeni alanlar yalnızca bir referans hızı ve çarpan verildiğinde üretilir.

```powershell
$frequency = [System.Diagnostics.Stopwatch]::Frequency
python -I -B .\tools\display217.py .\ekran-22.csv --hz $frequency --base-fps 30 --multiplier 4 --refresh-hz 144
```

`--hz` kaydı alan bilgisayarın QPC frekansıdır. `--refresh-hz` isteğe bağlı ekran sınırıdır. `--base-fps` oyun tarafından üretilen referans kare hızıdır. `--multiplier` 1 ile 8 arasında bir tamsayıdır. Örneğin 30 FPS, 6× ve 144 Hz için hedef 144 FPS olur. Araç çarpanın gerçekten uygulandığını varsayarak karelere etiket atamaz. Değişken çarpanda farklı hedefleri karşılaştırırken ayrı kayıtlar alın.

Her süreç, görüntü zinciri ve varsa ekran katmanı kendi `cadence` bölümünü alır.

- `above_target_1_5x` hedef aralığının 1,5 katını **aşan** ekran sürelerini sayar. Hedef yanlış girilirse sürekli yavaşlık da sayılır.
- `above_local_1_5x` önceki en fazla 31 bitişik ekran süresinin medyanının 1,5 katını aşan süreleri sayar. En az sekiz önceki ölçüm gerekir. `local_samples` bu karşılaştırmanın yapılabildiği örnek sayısıdır. 1 mikrosaniyeden büyük ölçüm boşluğu geçmişi keser ve `capture_gaps` değerini artırır. Uzun süre düşük kalan hızda yerel medyan da değişir.
- `by_type` bildirilen kare türüne göre sayıları ve p50, p95, p99, en uzun süreyi verir. `generated_between_application` iki uygulama karesi arasında bildirilen üretilmiş kare sayılarını gruplar. Tekrar, bilinmeyen etiket veya ölçüm boşluğu diziyi keser.
- `resumed_generated_runs` üretilmiş kare içeren iki tamamlanmış grup arasında en az bir sıfır üretimli grup görüldüğünde artar. `longest_zero_run_before_resume` böyle bir kesintideki en uzun sıfır dizisidir. Başlangıç ve bitişi gözlenmemiş kesintiler sayılmaz.

Bu eşikler inceleme adayı üretir. Sürücünün etiket desteği eksik olabilir. Etiketten AMD MFG veya XeFG'nin gerçekten kapandığı, görüntünün fiziksel sırası, giriş gecikmesi ya da takılmanın sebebi çıkarılamaz.

### Sentetik karşılaştırma

Her 1.200 satırın 20 tanesinde 22 ms, diğerlerinde sabit hedef aralığı kullanıldı. Aynı p99 ve 50 ms sayacına rağmen iki farklı sonuç çıkıyor.

| Oyun hızı | Çarpan | Hedef aralığı | p99 | 50 ms üstü | Hedefin 1,5 katı üstü | Yerel medyanın 1,5 katı üstü |
|---|---|---|---|---|---|---|
| 30 FPS | 2× | 16,67 ms | 22 ms | 0 | 0 | 0 |
| 30 FPS | 4× | 8,33 ms | 22 ms | 0 | 20 | 20 |

## Bellek ve toparlanma değişiklikleri

[OpenFG](../../OptiScaler/framegen/openfg/OpenFG_Pacer.cpp) ilk oluşturma veya büyüme yarıda kalınca yalnızca henüz kullanıma açılmamış yüzeyleri geri verir. Önceden kullanılabilen düşük çarpan korunur. Önceki boyuttan kalan ve mevcut üç saniyelik beklemeyi doldurmuş yüzeyler yeni ayırma denemesinden önce temizlenir. Böylece yeni boyut bütçeye ancak eski yüzeyler çıktıktan sonra sığıyorsa yeniden deneme çalışır. İki saniyelik deneme aralığı değişmedi. Eski üç saniyelik gecikme GPU tamamlanma kanıtı sağlamaz.

[AMD MFG yaması](../../tools/amd-mfg/queue.patch) başarısız büyümenin yeni katmanlarını topluca geri verir. Çıkış boyutu veya biçimi uyumsuzsa eski halkayı korur. Uyumlu çıkış ya da başarılı yeniden boyutlandırma gelene kadar ek üretim yapılmaz ve sağlayıcının 2× yolu kullanılabilir. Her iki `ResizeBuffers` yolu etkin çağrıların bitmesini ve sunum kuyruğundaki GPU işinin doğrulanmasını bekler. Bekleme, sinyal veya olay başarısız olursa kaynakları bırakmadan `DXGI_ERROR_WAS_STILL_DRAWING` döner. Bu kontrol ayrı üretim kuyruklarının veya son kapatmadaki bütün işlerin tamamlandığını garanti etmez.

İki uygulama da çarpan düşünce aynı boyutta yeniden kullanılabilecek yüzeyleri korur. Aşağıdaki sayılar 6× için ayrılmış tek bir halkanın **yalın görüntü verisi** hesabıdır. Sürücü hizalaması, diğer ara yüzeyler, AMD'nin 2× tabanı, eski boyutlar ve swapchain ek yükü hariçtir. XeFG sağlayıcısının dahili VRAM tüketimi bu sayılardan hesaplanamaz.

| Halka | Yüzey sayısı | 2560 × 1440, 4 bayt/piksel | 3840 × 2160, 8 bayt/piksel |
|---|---|---|---|
| OpenFG üretilen kareler | 6 × 5 | 421,88 MiB | 1.898,44 MiB |
| AMD MFG ek kareler | 6 × 4 | 337,50 MiB | 1.518,75 MiB |

## Test kapsamı

[Ölçüm ve davranış testi](../../tests/lemmylevni2/cadence22.py) seçili C++ üretim dallarını sahte sağlayıcı, saat, kaynak, olay ve kuyrukla derler. Her iki eski kaynakta kısmi ayırmadan sonra beklenmeyen canlı yüzeyler kaldığı doğrulandı. Düzeltilmiş kaynaklarda aşağıdaki sınamalar geçti.

| Yol | Sınama |
|---|---|
| Ekran analizi | 2×–8×, 100.000 satırlık sabit yavaşlama, 2⁵³ üstü QPC, ölçüm boşluğu, tekrar, bilinmeyen tür, eşik sınırı ve CLI |
| XeFG | 100.000 çevrimde önceden kabul edilmiş 2×–8× düzeyinden 1× geçiş ve dönüş, reddedilen açma ve kapama, 700.000 kılavuz denemesi, eksik derinlik veya hareketten sonra tek geçmiş sıfırlaması |
| Ortak DX12 kopyaları | 10.000 boyut değişimi ve çift temizleme, başvuru başına tek ertelenmiş bırakma |
| OpenFG | 18 ilk ayırma ve 12 büyüme hata konumu, bekleyen set, bütçe altında yeniden deneme, 1 milyon çağrı ve 1 milyon mükerrer kimlik, 786.878 kabul ve 2.360.631 üretim talebi |
| AMD MFG | 42 ayırma hatası, iki resize arayüzünde etkin çağrı, geç uyanma, zaman aşımı, aygıt ve fence hataları, 2.000 boyut değişimi, 1 milyon kuyruk adımında 2×–6×, yalnız gerçek kare, durdurma ve yeniden etkinleştirme |

XeFG sayım kabulü ve yeniden oluşturma ayrıca `xefg_rejection.py` ile, kılavuz kaybı ve biçim değişimi `fg213.py` ile sınandı. `xefg_al2_217.py` geç bildirimlerin kare kimliği üzerindeki belirsizliğini gösterir. Bu sonuçlar gerçek oyun performansı, bellek kullanım ölçümü veya sürücüdeki eşzamanlı çalışma testi değildir.

Linux üzerinde tekrar için temiz bir [MIT kaynağı](https://github.com/versodv/noexcuse-fg/tree/795c5c85e5bbc1c87328dd7a438d011c8e6ba51e) kopyası hazırlanabilir. `prepare.py` bu kopyayı yerinde uyarlar. `AMD22_SRC` verilmezse AMD'ye özel test açıkça atlanır.

```bash
export AMD22_SRC="$(mktemp -d)/amd22"
git clone --depth 1 --branch v1.5.5.1 https://github.com/versodv/noexcuse-fg.git "$AMD22_SRC"
python3 -I -B tools/amd-mfg/prepare.py "$AMD22_SRC"
python3 -I -B tests/lemmylevni2/cadence22.py
python3 -I -B tests/lemmylevni2/display217.py
python3 -B tests/lemmylevni2/fg213.py
python3 -B tests/lemmylevni2/xefg_rejection.py
python3 -I -B tests/lemmylevni2/xefg_al2_217.py
```

Yerel çalıştırmada AddressSanitizer ve UndefinedBehaviorSanitizer kullanıldı. Bu ortamın `ptrace` kısıtı nedeniyle LeakSanitizer kapalıydı. Sahte kaynak sayıları ve bayt toplamının test sonunda sıfıra döndüğü ayrıca kontrol edildi.
