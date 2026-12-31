# Pencere ve menüye dönüş

G2 kökünden, ilgili araştırma paketi kurulduktan sonra çalıştırılır. Tk gerekir. Çıktı dizini henüz bulunmamalıdır.

```sh
PYTHONPATH=.:s32 python3 s32/supplement/lifecycle32.py --model g32 --out .work/pencere-01
```

Program geçici ve ayrı bir Xvfb ekranında Neverball için iki yeni süreç açar. Önce easy, ardından fence yüklenir. Her biri boş bir yerel profille başlar. Oyun `trials.run` yol 5 ile başlatılır. Bu yol hareket ve dönüş girişlerini verir, ilk F3 ile ağı açar, oyun sonunda süreci normal yoldan kapatır. Görüntü kaydı ve GPU zamanlayıcıları kapalıdır. Kullanıcının masaüstüne giriş gönderilmez.

1. Başlıktaki kapalı durum, etkin model, SHA-256 öneki, ardından açılma görülür. Çalışan oturumun paylaşımlı paket kilidi altında ayrı bir dosya tanıtıcısıyla münhasır kilit alma girişimi engellenmelidir. Kaldırma çağrılmaz.
2. X11 ile 320×180 pencere 384×216 yapılır. Odak geçici küçük bir pencereye, sonra oyuna döner. Duraklama menüsünde F3 ile iki kez kapatıp açılır. Başlıktaki son işlenmiş kare sabit kalmalıdır. Esc ile devam edilir.
3. Pencere 320×180 boyutuna geri alınır. Bu kez Esc ile duraklatılır. Aynı tuş dizisi yinelenir ve Esc ile oyuna dönülür.
4. Kesintisiz izde hem pencere hem filtre boyutları denetlenir. Duraklama aralıklarında fizik adımı sabit kalmalı ve oyun karesi işlenmemelidir. İlk dönen oyun karesi dahil açık oyun karelerinin tamamında model uygulanmalıdır. Oyun hareketi, fizik ilerlemesi, temiz çıkış, paket kimliği, model yükleme ve çıkarım günlükleri doğrulanır. Sonunda kurulum yeniden denetlenir.

`lifecycle32.json` yalnız sayısal özet ve kimlikleri taşır. `pauses` menüde iki işaret arasındaki sunum sayılarını, `first_resumed` işlenmiş ilk oyun karelerini verir. Bu kısa işlev denetimi, dönüşteki piksellerin doğruluğunu, 30 dakikalık dayanıklılığı veya fiziksel ekran kartı hızını ölçmez.

İlk denemede easy tamamlandı. Fence açılışında soğuk hazırlık 13,485 saniye sürdü ve 10 saniyelik başlık bekleme süresi aşıldı. Böyle bir çalıştırma geçerli sonuç üretmez. İkinci denemede başlık bekleme süresi 45 saniye, genel kesme süresi 60 saniye yapıldı. Kare, boyut, kimlik ve hata koşulları korunarak ilk dönüş karesi ile hareket denetimleri eklendi.

Paylaşılan işlemcide düşük öncelikli ikinci denemede easy ilk yüklemesi 46,720 saniye sürdü. Bu çalışma da süre aşımıyla geçersiz kaldı. Üçüncü deneme aynı kodla, tek bir mantıksal işlemciye sabitlenmiş olarak normal öncelikte başlatıldı. Geçersiz koşuların günlük özetleri `evidence/lifecycle32-failures.json` içindedir.

Üçüncü çalışmada easy odak, boyut ve menü kontrolleri geçti. Fizik adımı 428'e ulaşmasına rağmen topun x ve z konum aralığı sıfırdı. Otomatik ileri girişin kısa zaman aralığı, seyrek sunumda atlanabilir. Hareket şartı korunarak iki sahnede de ikinci dönüşün ardından 1,25 saniye sol ok basılı tutuldu. Hedef 4 saniye ve en az 30 oyun karesine çıkarıldı. Uygulama tek mantıksal işlemcide normal öncelikle çalıştırıldı.

Dördüncü denemede easy hareketi doğrulandı. Pencere boyutu değişmiş olsa da SDL odak ve boyut olaylarını aynı döngüde aldı. 384×216'da ilk etkin oyun karesi odak kaybından sonra geldiği için deneme kaldı. Son sürümde X11 boyutu doğrulandıktan sonra filtre günlüğündeki yeniden boyutlandırma olayı da beklenir. Başlık için 60 saniye, genel kesme için 90 saniye ayrılır. İki çözünürlükte de menü açılmadan önce etkin oyun karesi işlenmesi gerekir.

## Son koşu

`g32` ile iki sahne de geçti. Easy'de odak dönüşü ve menü dönüşündeki ilk etkin kareler 45 ve 62, fence'te 43 ve 59 oldu. Her oturumda ağ 29 oyun karesinde uygulandı. Atlanan etkin kare ve kayıtlı işleme hatası sıfırdı. İki oturumda da münhasır kilit reddedildi. Kurulum kimliği değişmedi. `evidence/lifecycle32.json` içindeki iz özetleri, `evidence/lifecycle32-easy.csv.gz` ve `evidence/lifecycle32-fence.csv.gz` açıldıktan sonra dosyaların SHA-256 değerleriyle karşılaştırılabilir. Bu iki izde oyun görüntüsü bulunmaz.
