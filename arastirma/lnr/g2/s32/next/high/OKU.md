# R15 ve C7 yüksek çözünürlük ile yeniden giriş

Linux, özel Xvfb, llvmpipe, Neverball easy. Modeller ve shader kaynakları kurulu paketle eşleşiyor. Tanı köprüsü ve oyun ana döngüsünün kopyası değişti. Çalıştırılabilir dosya kimliği farklıdır. Sonuçlar kısa işlev denetimidir. Hız, kararlılık, Windows, masaüstü veya fiziksel ekran kabulü vermez.

G2 kökünde kurulu deneme dizini ve yeni bir çıktı yolu seçin. Önceden hazırlanmış oyun SDK’sını ve stock/data dizinini salt okunur kullanır. Kopyalanan oyun kaynakları ve ham kareler geçicidir. Kurulumun ağırlık, kaynak ve dosya kimlikleri değiştiyse işlem durur.

```sh
python3 -B -m unittest discover -s s32/next/high -v
LP_NUM_THREADS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python3 -B s32/next/high/high_probe.py .work/lumen/bin-8ce0d0* .work/lumen/high-repeat-01
python3 -B s32/next/high/verify_meter.py .work/lumen/bin-8ce0d0*
```

İkinci komut özel Xvfb soketi açabilen yalıtılmış ortam gerektirir. Her rota ara klasöründe ayrı süreç açar. Başka modele geçerken aynı biçimde gerçek kurulumunu gösterin. D9 ile yalnız yeniden derleme denendi.

## R15 tam görüntü ölçümü

R15 (LNG3 sürüm 13) için 96×96 merkez çıktısını hesaplarken giriş kırpılmaz. İkinci C++ yürütücüsü tam doğrusal kareden özgün 32×32 örneklerle sahne katsayısını bulur. Yalnız çıkış koordinatları ve ara bellekleri küçültür. Kaynak ve ikili özetleri `r15-high.json.gz` içindedir. Üçüncü komut yalnız CPU tanısını tekrarlar.

311×233 denetiminde aynı 168×168 merkezin dışı 0,02 iken oran 0, 0,92 iken 1 oldu. Her iki merkez çıktısı da tam kare CPU ile bit düzeyinde aynıydı. Ara karışım için yalnız yapay alanda iki dış parlaklık denendi. 0,695 düzeyinde oran 0,5522518 idi. Tam alan ile özel merkez arasında tepe hata sıfırdı. Eski kırpılmış giriş 9.216 merkez pikselinin tümünde farklı sonuç verdi. Doğrusal RGB tepe farkı 0,27160257 oldu.

| R15 kısa denemesi | Aktif büyük fizik adımları | İlk dönen oyun karesi |
|---|---|---|
| 1080p doğrudan | 22, 24, 25 | — |
| 1440p doğrudan | 65, 66, 67 | — |
| 1080p boyut ve menü | 5, 6, 14 | 55 |
| 1440p boyut ve menü | 11, 13, 19 | 45 |

Bu dört rotanın 22 oyun sunumunda Z=P ve X/Y alfa eşit. Etkin 18 örnekte merkez CPU farkı en çok bir RGB8 kodu. Easy bölümünde etkin karelerin CPU sahne katsayısı hep 1 çıktı. Bu oyun kaydı iki kol arasında geçişi doğrulamıyor. İlk olumsuz kontrolde erken Enter sonrası ilk X tepe kodu 1, etkin fizik adımı yalnız 38 idi. İkincisinde Z 1920×1080, P 320×180 oldu. İkisi de kaldı. Eski tam siyah ve 255 uç değerleri R15'te de doğrudan tekrarlanmadı.

## C7 ilk inceleme

- İlk turda tek bir etkin fizik anı bazı doğrudan girişlerde yeterli görünüyordu. Eski ara bayrağı `legacy_all_checked` adıyla sakladım. Son denetim ilk kapalı kareyi saymıyor, büyük boyutta en az iki farklı pozitif etkin fizik anı istiyor. İlk turun doğrudan denemeleri kaldı.
- Neverball ana döngüsünde 1.000 ms ve üstü dt atılıyor. Yazılım çizimi uzun sürünce sonraki bir milisaniye 90 Hz fiziğe yetmeyebiliyor. Deneme kopyasında yalnız reddedilen döngünün ardından 12 ms gerçek süre bırakıldı. Oyun gerçek saati tekrar okur. Yeni zaman veya fizik adımı üretilmedi. Atılan süreler sayaca yazıldı. Bu değişiklik ölçüm ve ürün yoluna aktarılmadı.
- Ready durumunda hemen Enter veren 1440p kontrolünde ilk X sahnesinin en yüksek kodu 1, oyunun kendi karartması 0,998 idi. Tam siyah yeniden oluşmadı. İlk etkin andan sonra adım 34'te kaldı. Karartma bitene kadar otomatik Enter'ı bekleten ve uzun karede toparlanan ikinci turda 1080p etkin adımları 21, 22, 23 ve 1440p adımları 45, 46, 47 oldu. İki değişken birlikte olduğu için etkiyi tek başına birine bağlamıyorum.
- 1080p Z okuması ile sunum arasına küçültme isteği koyunca çizim alanı 1920×1080 iken gerçek X11 yüzeyi 320×180 oldu. Ortak sol üst alanın RGB farkı sıfır. Eksik alana değer uydurulmadı ve kayıt kaldı. Eski 255 farkı doğrudan tekrarlanmadı. Artık yalnız özel oyun penceresinin sunum sonrası gerçek alanı okunuyor.
- Küçültme isteğini sunum tamamlanınca sonraki kare sınırına alan kontrolde iki çözünürlükte de 9, 10 ve 18. etkin büyük fizik anları gözlendi. 320×180'e dönüş, Esc ile menü, ilk oynanışa dönüş ve tekrar büyütme kontrol edildi. İlk dönen kareler 1080p rotasında 40, 1440p rotasında 36 idi. Dışarıdan keyfî zamanlı boyutlandırmanın bütün durumları çözülmedi.
- Dört düzeltilmiş rotadaki 22 oyun sunumunun tamamında Z ve P eşit, X/Y alfa korunmuştu. Kapalı yolda X=Y. Etkin 18 örnekte ortadaki 96×96 bölgede bağımsız C++ CPU farkı en çok bir RGB8 kodu oldu. C7 için 24 piksel, sürüm 9–12 için 36 piksel çevre payı ayrılır. Tam ekran CPU eşliği ölçülmedi. Görünür değişiklik merkezdeki yarım genişlik ve yükseklikte sınandı.

`c7-high.json.gz` iki aşamadaki 12 koşunun imzalarını ve isimsiz kare ölçülerini içerir. İkinci aşamadaki altı kısa koşu güncel komutun planıdır. C7 kayıtlarındaki betik özeti genel sahne hesabı eklenmeden önceki sürümdür. Güncel betik ve yardımcı özetleri R15 kayıtlarında ayrıca doğrulanır. İlk deneme kopyası ve son kopyanın yürütücü özetleri ayrıdır.
