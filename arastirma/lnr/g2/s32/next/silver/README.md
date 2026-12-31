# Silver görünümü ve yerel karşılaştırma

**Daha yakın ve görünüm kabulü ayrı ayrı ÖLÇÜLMEDİ.** Linux x86_64 araştırma ortamında doğrulanmış gerçek R/R2, yetkili bağımsız Silver kayıtçısı, Wine ve /dev/dri yoktu. İncelenen A1 ve G2 özel veri ağaçlarında capture.json, r.json, repeat.npy veya ayrı Silver oynatıcısı bulunmadı. Ürünü, asıl kurulumu veya kayıtları açmadık. A1'in `docs/referans.md` ve `docs/entegrasyon.md` bulguları etkin katman, ABI ve D3D12 kayıt çağrılarını tanımlıyor. Kayıpsız NPY oynatan bir Silver komutu doğrulanmadı.

`paired.py` yerel hazırlığı, iki ayrı kayıt isteğini, yetkili kayıtçıdan dosya teslimini ve ölçümü yönetir. **Silver'ı çalıştıran bir yakalayıcı içermez.** Eksik bileşen, ayrı lisanslı ortamda X'i kayıtlı ayar ve zamanla oynatıp gerçek çalışma telemetrisini ve görüntüleri dışa verebilen bir kayıtçıdır. Ona erişim ve gerçek oturumlar olmadan edinim tamamlanamaz. Araç ağ bağlantısı açmaz. Harici kod, görüntü ve ağırlık modele veya eğitime girmez.

## Başlatma

G2 kökünde Python 3.12, NumPy, Pillow, CPU PyTorch ve değişmeyen A1 kaynakları kullanılır. Girdi, istek ve rapor yolları yerel `.work` altında olmalıdır. Örneklerde pilot yerine değerlendirilecek LNG3 ağırlığını kullanın.

```sh
python3 s32/next/silver/paired.py doctor
python3 s32/next/silver/paired.py compare --model s32/next/models/pilot.lnr
python3 s32/next/silver/paired.py collect --model s32/next/models/pilot.lnr --input .work/Silver/kaynak --out .work/Silver/gelistirme --wait 900
```

İlk komut dondurulan doğrulama bileşenlerini ve ayarları kontrol eder. İkinci komut giriş yokluğunu gösterir. Üçüncüsü hazırlığı, sıralı teslimleri ve ölçümü tek işlemde bağlar. `--wait` saniye cinsinden **her teslim** için bekleme sınırıdır. Sıfırda beklemez. `pending` varsa aynı komut, aynı dosyalarla kaldığı istekten sürer. Her aileye ayrı `--input` verilir. Sadece hazırlık için `prepare --input .work/Silver/kaynak --out .work/Silver/hazirlik` kullanılır.

## Kayıtçı sözleşmesi

1. İzinli giriş klasörüne `x.npy`, `valid.npy`, `hud.npy`, `skin.npy`, `mv.npy` ve `source.json` koyulur. A1 LNR-R1 şekilleri, tam aralıklı doğrusal Rec.709 float32, bağımsız ikili maskeler, akışta şimdiden öncekiye piksel birimi geçerlidir. `source.json`, `s32/docs/silver32.md` içindeki capture.json alanlarını taşır. `sha256` yalnız beş giriş dosyasını kapsar. `pair.x_sha256` X dosyasının özetidir. `recipe_sha256` bağımsız aileyi belirleyen kaynak tarifinin, `runtime_sha256` ve `recorder_sha256` yetkili yerel ikililerin özetleridir.
2. `pair` nesnesinde model ve görüntü boyutu, ilk kare, evreler için ısınma sayısı, jitter, profil, etkin kişi ve ten ayarları, ton, ölçek, pozlama ve diğer tüm R1 ayarları sabittir. `timeline` her girişte `id, time_us, phase, jitter_xy, exposure` taşır. Her oturum buna uyar. İsteğe bağlı `inspection` nesnesinde `independent=true`, kaynak açıklaması `source` ve önceden bağımsız işaretlenmiş `defect_boxes` listesi bulunur. Her kutu sıfır tabanlı [kare, x, y, en, boy] biçimindedir.
3. `case-00/r/request.json` birinci oturumun tekil isteğidir. Kayıtçı üst klasördeki aynı X'i temiz oturumda işler. Kapatıldıktan sonra önce `r/r.npy`, en son atomik olarak `r/r.json` bırakır. Yeni `repeat/request.json` ancak ilk teslim doğrulanınca çıkar. İkinci temiz oturum aynı şekilde `repeat/repeat.npy` ve `repeat/repeat.json` bırakır. Dosyaları tekrar kullanmayın. İlk çalışmayı açık tutmayın.
4. Her günlükte R1 ve Silver32 şartlarına ek olarak `request_sha256` alınan istek nesnesinin `r1pair.digest` özeti, `runtime_sha256`, `recorder_sha256`, `effective_family` ve `finished_ns` bulunur. Başlangıç ve bitiş aynı bilgisayarda Unix nanosaniyesidir. Günlükteki `rows` her karede R1 telemetrisine ek olarak ayrı ayrı `jitter_xy, exposure, model_size` içermelidir. İstenen ve etkin model ayarını, geçmişi, sıfırlamayı, atlanan kareyi, ABI'ı ve sıra bilgilerini menü değerinden türetmeyin. Gerçek kaynak beyanı ve izin bağımsız incelenmelidir. Dosya özetleri ve farklı istekler kayıtçının dürüstlüğünü kanıtlamaz.
5. Sonuçta `case-00` kökünde on R1 dosyası ve `capture.json` içinde iki `requests` kaydı vardır. `report.json` toplu sayısal özettir. Aynı piksel çıktısı farklı oturum zamanları, ayrı etkin günlükler, iki farklı tekil istek ve ayrı fiziksel dosyalarla geçerli olabilir. Eski eksik günlükler sonradan uydurma alanlarla tamamlanmaz. Yalnız eski biçim için eski doğrulayıcı kullanılabilir.

Şema örneği `tests/test_paired.py` içindedir. Bütün örnekler açıkça sentetiktir. Yanlış model, eksik veya tekrarlanmış oturum, yanlış jitter, kaymış zaman, değişen profil ve eksik dosyalar durdurur. Bir duraklama veya yeniden başlatma için ayrı kare etiketi gerekir.

## Ön kilit

Eski `s32/lnr.py reference` bölümü iletir ama kilit seçeneği yoktur. `s32/silver32.py` iki seçeneği de alır. Yeni girişin bölüm ve kilidi birlikte ilettiği test edilir.

```sh
python3 s32/next/silver/paired.py lock --model s32/next/models/pilot.lnr --split exam --source --input .work/Silver/yeni --exclude .work/Silver/kaynak --lock .work/Silver/on.json
python3 s32/next/silver/paired.py collect --model s32/next/models/pilot.lnr --split exam --input .work/Silver/yeni --lock .work/Silver/on.json --out .work/Silver/sinav --wait 900
```

Her görülmüş eğitim ve geliştirme ailesi `--exclude` ile bildirilir. Kayıtlar hazırsa ön kilit ilk komutta `--source` olmadan ve `--input` olarak açılmamış capture.json klasörleriyle alınır. İkinci komutta `collect` yerine `compare`, çıktı için klasör yerine yeni bir JSON yolu kullanılır. Kilit ağırlık, mimari, kontrol ve ölçüm kaynakları, çalışma kitaplıkları, aile sırası ve manifestleri bağlar. Sınav kullanımı başlamadan tek seferlik `.opened` kaydı yazılır. Değişmiş veri, kod, ağırlık veya eksik kilit durdurur. Geliştirme verisi, sentetik kaynak veya eksik kapsam nihai başarı sağlayamaz. Eksik erişim nedeniyle gerçek sınav açılmadı.

## Kararlar

* `closer` her ailede aynı geçerli ve HUD dışı kararlı piksellerde X, S32 ve G32'nin R uzaklığından Y'nin uzaklığını çıkarır. Tüm sahne, sabit ve hareketli alanlar ayrı geçmelidir. Her grupta en az 8 aile, aile başına en az 64 piksel, eşit aile ağırlığı, tohum 2027 ile 4.000 eşli örnek ve %95 aralık kullanılır. Kazancın alt sınırı 0,0001'i ve ortalama tekrar tabanını aşmalıdır. Tekrar düzeltilmiş eşli alt sınır da pozitif, en kötü ailenin düzeltilmiş farkı en az −0,001 olmalıdır. Gürültü belirleyiciyse BELİRSİZ. Tek bir kontrolde iyileşme kendi satırındadır.
* `appearance` eski Silver32 görünüm sınırlarını iki grupta ayrı uygular. Hareket uzunluğu tam 0,05 pikselde sabittir. Önceki kare uzunluğunun karesini kayan noktada karşılaştırmanın sınır hatası ayrıca sınandı. MAE, parlaklık, 2× ve 4× ölçek, kontrast, gradyan, doku, gölge ve kroma ≤ min(0,01, 0,25 × ham uzaklık). Güçlü etki RGB normu ≥0,01. Kazanç 0,90–1,10, enerji 0,81–1,21, kosinüs ≥0,95, dik RMS ≤0,005, zayıf bölge ortalama değişimi ≤0,002. Her marj R2 gürültüsüyle sınanır.
* FP32 ve sRGB8 ayrı tutulur. sRGB8'de X kodlanıp çözülür, S32, G32 ve Y aynı girişten hesaplanır, çıktılar ve R/R2 bir kez kodlanıp çözülür. X yuvarlama ile değişmişse Silver'ın gerçekten aldığı girişle eşlik kurulamadığı için bu taraf yalnız tanısaldır. Tam eşlik için kayıp olmadan sRGB8'den doğrusal float32'ye çözülmüş aynı X'i tüm katılımcılara sağlayın.
* Bağımsız inceleme varsa temiz alandaki görünüm ve kusurlu alanda X'e göre gradyan farkı ile akışla hizalanmış düzeltme değişimi de verilir. Bunlar konum veya iz sınavının yerine geçmez. İşaretleme yoksa bölge sonucu boş kalır. Ana tüm-sahne sonucu korunur.

## Yerel pencere

```sh
python3 s32/next/silver/viewer.py --model s32/next/models/pilot.lnr
python3 s32/next/silver/viewer.py --model s32/next/models/pilot.lnr --input .work/Light32/dev --input .work/lumen/play-XXXX/result.json --check
```

Yollar gerçek yerel geliştirme ve aynı adayın oynatma kaydıyla değiştirilir. `--check` pencere açmadan doğrular. Yetkili geliştirme R'si için on dosyalı klasör de `--input` olabilir. G beş eş merkezli paneli açar. R yoksa panel boştur. F3, W, D, tekerlek, sağ sürükleme, oklar ve boşluk eski görüntüleyicideki gibi çalışır. A ve B arasındaki yatay profil ortak kırpmanın orta satırında en yüksek mutlak kanal farkını 0–255 ekran koduyla gösterir. En iyi, ortanca ve kötü seçimleri Light32 doğrusal hatasıyla, geliştirme kümesi yoksa dört sentetik kontrolün koruma hatasıyla yapılır. Hareketli seçim ardışık giriş değişimini, sorunlu seçim hedefe en yüksek kod farkını bulur. Hedefsiz oyun kaydında bu yalnızca X'e en büyük değişimdir. Sunum alanları ve çevrimdışı Y ayrıdır.

Sanal ekranda pencere açma ve profil sınandı. Yerel pilotla 8 Light32, bir oyun kaydı ve 4 kontrolde 377 kare başsız okundu. Gerçek R paneli sınanamadı. İlk pencere denemesinde korumalı ortam X11 soketini engelledi. Kullanıcı ekranından bağımsız özel Xvfb ile test geçti.
