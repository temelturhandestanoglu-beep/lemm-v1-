# Sade V4 • B geçmişi, ton ve hareket

26 Aralık 2026 · Araştırma · Temel 6e66c890 · İşlemci simülasyonu ve yazılımsal Vulkan

**Sonuç**　Hibrit aday, sabit N3 referansı ve kamera duruşu açısından en iyi devam noktası. Koyu duvar, ışık değişimi, yanlış B'nin kenara taşması ve gerçek donanım ölçümü açık kalıyor. Sade V3 yerinde kaldı. Bu dizinde kurulum veya oyun sürümü yok.

## Neyi değiştirdik?

A, ilk geçişin katkısı. B, ikinci geçişin eklediği fark. İki katkı sırayla ölçüldüğü için birisi geçmişten geliyor. X güncel ve işlenmemiş giriş. A ve B'nin yarısını ±0,0195 ile sınırlayıp sırasıyla a ve b diyoruz. n ile m bunların bitişik dört komşudaki ortalamaları. Yeni ek terim tüm yöntemlerde işlem uzayında en fazla ±2/255. Sonraki renk dönüşümü ve yuvarlama ekranda başka fark üretebilir.

- raw önceki dört komşu. blend önceki kademeli yöntem. Denetim kodu koruma dizininde.
- spatial, B−0,8A farkının dört komşuya aykırılığına bakıyor. balanced, buna mutlak hata eşiği ve taze ölçüm farkı ekliyor. İlkinde geniş, aynı yöndeki sapma gizlenebiliyor. İkincisi temiz ton değişimine de müdahale ediyor.
- anchor, yalnız A ile çalışıyor. Yönü korunmuş n için 0,25(a+n) kullanıyor. B bozulması ek işlem yoluyla yan piksele sıçramıyor. A hatasına duyarlılığı artıyor.
- ac için 0,375n + 0,125a + m − b. Ortak B hatası, sınırlama devreye girmediğinde, m ve b içinde aynı kalırsa ek terimde giderilir. B'nin gerçek V3 sonucundaki etkisi devam eder.
- hybrid için 0,125(n+a) + m − b + 0,1875b. Kısmen B'ye dönmek N3 yakınlığını iyileştirdi. Üç Vulkan denemesinde de yeni yüzey ilan edildiğinde g_new oranında V3'ün zaten onardığı merkez katkısının %38'ine geçiliyor. CPU hesapları kararlı gösterim varsayımıyla bu iç değeri kullanmaz.

Bu üç adayın geçici shader'larında ek doku örnekleme, bariyer, tarihçe veya yeni ağ çağrısı yok. İki üst geçişe ait ölçümler ve yazılan geçmiş korunuyor. Statik Sade yolunda 173 görüntü okuması, 47 yazma, 18 bariyer. Aritmetik sayımı V3 1.535, anchor 1.567, ac 1.563, hybrid 1.564. İşlem sayısı gerçek kartın hızını belirlemez. RX 9070 XT kare süresi, FPS, %1 düşük FPS veya giriş gecikmesi ölçülmedi.

## Neden tek eşik çözmüyor?

boundary.py şu dar durumu gösteriyor. Düz bir yüzeyde taze A dört kod ve eski A aynı. Okunan B dokuz kod. Gerçek B dokuz da olabilir, dört olması gereken B yanlış okumayla beş kod da yükselmiş olabilir. Bu deneyin gözleyebildiği bütün sayılar aynı. Temiz dört ve dokuz okumalarında V3 ekran farkı 7,50, raw 8,45 kod. İki temiz durumda raw'ı aynen isteyen bir yöntem, aynı girdilerin hatalı olduğu durumda da 8,45 üretir. Farkı 7,50 ile sınırlamak için en az bir temiz uçta en az 0,475 kod sapma gerekir. Bu, kullanılan kısıtlı durum için bir karşı örnek. Tüm görüntü işleme sistemleri hakkında genel bir sınır değildir.

## Sabit görüntü

[Kaynağın sabit sürümü](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack) The Witcher 3'te tek sahne, 310.9.16 Small FP8, RenoDX, dokuz JPEG. 192 satır başlık çıkarıldı. 128 bölge içinde 64 geliştirme, 32 seçim ve 32 sonuç alanı kullanıldı. Stil başına 373.248 sonuç pikseli var. Bu bölgeler daha önce görüldü. Adaylar canlı oyunda aynı stille etkin olmayabilir. N3, NVIDIA DLL'inin üç kez çalıştırıldığı kayıt, N1 tek değerlendirme. Sade 3.00 bir güç ayarı. Görüntü sayıları sabit RGB formülüdür, eğitimli ağ çalıştırılmadı.

| Stil | V3 N3 | raw N3 | hybrid N3 | V3 N1 | hybrid N1 | N3'te gerileyen alan |
|---|---:|---:|---:|---:|---:|---:|
| Standard | 5,113 | 4,725 | 4,681 | 8,554 | 9,222 | 1/32 |
| Natural | 4,218 | 3,808 | 3,736 | 7,936 | 8,660 | 1/32 |
| Cinematic | 3,402 | 3,054 | 3,000 | 7,547 | 8,289 | 0/32 |

RMS düştükçe hedefe yaklaşılır. N3'teki azalma %8,44, %11,41, %11,80. N1'den uzaklaşılıyor. N3 kazancını kullanıcı algısı veya tüm oyunlar için yüzde kalite artışı olarak okumayın.

## Vulkan sınamaları

[Okuma hatası](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51993416138) ve [üçlü karşılaştırma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51993955654). 384 × 216, iki farklı deterministik vekil ağ, özgün RenoDX ana kodu. 2 × (240 + 240 + 1.056 + 3.600) = 10.272 işlenmiş kare. Aynı sahnelerin yöntem ve kontrol tekrarları dahil. 164 ortak kontrol satırı tekrarda birebir eşleşti. 1.00 ve 2.00'da denenen örnekler V3'le eşleşti. Aynı kodun tüm oyunlarda eşitliği sınanmadı.

1. A tazeyken iki dikdörtgende B'ye kırmızı, yeşil ve mavi için sırasıyla +12, −8, +6 kod eklendi. Gerçek geçiş sırası çalışma anında doğrulandı. Her 12 karede yalnız beş A karesi etkilendi. B ve ilk yükleme karelerine bulaşma yok. Her aday kendi temiz ikiziyle kıyaslandı. Geniş alan içi RMS V3 10,934, raw 11,892, anchor 10,933, hybrid 11,383, balanced 10,034. Dıştaki tek piksellik şeritte V3 ve anchor sıfır, raw 0,574, hybrid 0,721, balanced 0,645. Yanlış B miktarı yapay olarak sabit. Oyunda bu sıklıkta olacağı sonucu çıkmaz.
2. Yavaş kamerada altı kesirli hız ve iki ağ kullanıldı. Dur-kalk RMS V3 0,4212, raw 0,4263 ve hybrid 0,4159. Hybrid 12 koşulun hiçbirinde V3'ü aşmadı. Genel zamansal hata 0,5656 → 0,5642, ancak 3/12 koşulda yükseldi. İki tam piksel hızı da ayrıca denendi. Kamera metriği iki tam vekil geçişe uzaklığın hareketle taşınan zamansal değişimidir. Açılan piksel merkezi bulunmayan 0,125 hızını o ölçüden çıkardık.
3. Koşan karakterin arkasındaki yüzey ile hiç kapanmayan aynı duvar eşlendi. 30, 45, 60, 90 kaynak kare/sn. İlk üç karede iki kodu aşan alan kesintisiz 12 eşte V3 %7,92, raw %24,15, hybrid %7,53 oldu. Kanal başına ortalama mutlak fark V3 0,9102, raw 1,3034, hybrid 0,9247. Hybrid 7/12 koşulda V3'ten yüksek. Renk farkı 0,5861 → 0,7308. Koyu duvarda 0,0965 → 0,3475. Ağ katkısının üç kare kesildiği ağır koşullar da dahil 32 eşte ortalama 5,8322 → 6,0105. Işık söndükten sonra altı karelik hata 0,7001 → 0,7688. Alan küçülürken kalan piksellerdeki fark artabiliyor.

## Ek CPU sınamaları

Hareket ve girişler aynı kalırken A veya B'yi başka bir yüzeyin katkısıyla karıştıran 168 temiz-bozuk çift ve 576 hareket adımı farklı yöntemlerle tekrarlandı. Kırılganlık sınamasında dört 2.048 karelik dizi var. Aynı 8.192 adım yöntemler arasında yeniden kullanılır. methods ve mix içindeki karşılıklar sentetik ekran hesabıdır. Vulkan'ın gerçek geçmiş onarımı, güven ve renk işleme yollarının tamamını içermez.

- corrected yalnız yeni B ölçümü kendi geçmişiyle uyuşmuyorsa A düzeltmesini dener. ac'nin sabit formülü korunur. Kasıtlı yanlış A ve B bölümlerinde zamansal RMS 4,407 → 4,353 ve 5,537 → 5,436. Sürekli hareket 0,578 → 0,585, B dış şeridi 0 → 0,441. Paketlenmedi.
- guarded yalnız A ve X'ten öğrenilen kanal ortaklı bir katsayı takımıyla başlar. Taze B değişince A'yı sınar. B dış şeridinde sıfırı korur. A dış şeridinde 0,260 → 0,314 ve frenlemede 0,218 → 0,224. Standard, Natural, Cinematic için sabit N3 kazanımının yaklaşık %84, %99, %84'ü kalır. Görülmüş stillere uydurulan katsayılar için genelleme kanıtı yok.
- Daha çok ağırlık içeren yalnız Standard eğitimi aynı stilde 4,667, Cinematic'te 3,270 verdi. Aşırı uyum riski nedeniyle elendi. Bu ek denemeler CPU keşifleridir. Vulkan adaylarıyla birleştirilip tek bir sonuca dönüştürülmedi.

## Tekrar

Deney arşivinde bkontrol ve koruma yan yanadır. bkontrol konumunda Python 3.12, NumPy ve Pillow ile aşağıdaki komutlar çalışır. İlk üçü arşivdeki kayıtları doğrular, sonuncusu sayısal testleri geçici klasörde tekrarlar. Büyük kare ölçümleri ve shader dökümleri arşivdedir. GitHub'daki özetler evidence altında bulunur.

```sh
python -B measure.py
python -B audit.py
python -B validate.py
bash repeat.sh data
```

Yazılımsal Vulkan için kaynak dalının tamamı, Linux derleyici ve V3 SPIR-V dizini gerekir. İş akışı ayarları ve bağımlılıkları arastirma/sade-v4/TEKRAR.md içinde. Dalın kökünden çalıştırılır. Önceki olağan doğrulama betiği deneyden sonra ilk hâline döndürüldü.

```sh
h=arastirma/sade-v4/bkontrol
sha256sum -c arastirma/sade-v4/v3.sha256
bash "$h/static.sh"
bash "$h/mixstatic.sh"
for mode in base alt; do
  EDIT="$mode" bash "$h/inject.sh" "$V3_SPV"
  EDIT="$mode" bash "$h/batch.sh" "$V3_SPV"
done
```
