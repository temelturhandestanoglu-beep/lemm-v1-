# Temas deneyi · Gölge ve yüzey açılması

**Tek kodluk fark, aynı renkle aynı kararı verdi.** Renk farkını 0’dan 1’e çıkardığımızda 12 sahne ve maske çiftinin hiçbirinde merkez güven eşiği, `g_new > 0` veya `g_new >= 1` değişmedi. İki vekilin tüm sayaçları ve nokta sırasına göre tutulan gösterge özetleri eşleşti. Aşağıdaki sayılar tek vekil içindir.

| Eşlenen durumlar | Kod farkı | Merkez güven kararı farklı | `g_new > 0` farklı |
|---|---:|---:|---:|
| Nesne ile gölge, derinlik açık | 0 veya 1 | 0 | 1.408 |
| Nesne ile gölge, derinlik kapalı | 0 veya 1 | 0 | 1.344 |
| Nesne ile gölge, iki derinlik koşulunda da | 20 | 0 | 0 |
| Yalnız merkez ile yalnız çevre, tüm sahnelerde | 1 | 0 | 0 |
| Yalnız merkez ile yalnız çevre, tüm sahnelerde | 20 | 1.408 | 0 |

Her hücre tek bir eşlenik koşulda **1.408 nokta** içindir. Aynı sonucu veren koşullar aynı satırda gösterildi. İlk üç satır her maske için geçerli.

Tam açılma eşiği de bağlama duyarlı. Bir kod farkla ve derinlikli nesnede, yalnız çevre değiştiğinde 1.408 noktada `g_new >= 1` görüldü. Yalnız merkez değiştiğinde bu sayı sıfırdı. Daha güçlü bir karşı örnekte, 20 kod farkla yalnız merkez değiştiğinde derinlikli ve derinliksiz nesne ile gölgenin **tüm kayıtlı bitleri** her noktada aynıydı. Dört kaydın da tek histogram anahtarı `053`. Bu sonuç sürekli güven değerlerinin de aynı olduğunu göstermez.

Önceki kare verisi 50.688 noktanın 29.184’ünde hazırdı. Bu noktalarda merkez ve çevre değişimi giriş RGB’siyle her seferinde uyuştu. Kalan 21.504 noktada o yol çalışmadı. Bir kodluk nesne farkında her maskede yalnız 1.024 noktada okuma yapılırken bir kodluk gölgede hiç yapılmadı.

## Koşullar

Bir koyu duvarın üzerinden 80 × 120 piksellik bir desen her karede 12 piksel sağa gidiyor. İki ayrı sahnede oyun RGB’si kare kare aynı. Birinde ön yüzeyin kendi hareket vektörü var ve derinlik açıldığında önde yer alıyor. Diğerinde duvar üzerindeki gölge hareket ediyor, duvarın vektörü sıfır ve derinliği sabit. İkisini de derinlik kılavuzu açık ve kapalı çalıştırdık. Duvar RGB’si (48, 44, 40). Desen her kanalı 0, 1 veya 20 kod koyulaştırıyor. Sıfır kodda ön yüzey duvarla aynı renkte. Sıfır kodlu gölge hiçbir girdiyi değiştirmeyen kontrol.

Her karede desenin arka sınırındaki **aynı koordinatları** üç maskede ölçtük. O anda merkez ve dört çapraz komşu açık duvarda. Önceki karede `both` için beşi de desenin içindeydi. `centre` için yalnız merkez, `around` için yalnız dört komşu içerideydi. Çapraz örnekler her iki eksende ±4 piksel ötede. Dört piksel kalınlığındaki yatay şeritler ve aralıklar bütün görüntüde başka pikselleri de değiştirir. Bu yüzden karşılaştırmanın kapsamı yalnızca bu beş noktadaki eşleşmedir. Geniş çevre ve önceki karelerin tamamı sabit tutulmadı.

Her koşulda 384 × 216 çözünürlükte 12 kare var. İlk kare geçmişi başlatıyor. Kalan 11 karede sekiz banttan 4 × 4 nokta alındı. Her satırda 1.408 piksel ve zaman çifti bulunur. 3 maske × 3 renk farkı × 4 kılavuz ve sahne birleşimi × 2 vekil × 2 gösterim × 12 kare = 1.728 işlenmiş kare. Birbirine yakın örnekler ve iki vekil bağımsız tekrar sayılmaz.

## Denetimler ve dosya biçimi

[Üretim shader’ının](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp) geçici kopyasında yalnız yerel değişkenlerle iç kararları kaydettik. Geçmiş yazıldıktan sonra gösterim çıkışına üç sayaç kodu koyduk. Üretim dosyası ve hareket, güven, geçmiş hesapları değişmedi. [Sahne sürücüsü](contact.cpp) her gösterimi işaretsiz V3 kontrolüyle eşliyor. Ağ girdileri, yeniden başlatmalar, oyun RGB’si, çağrı sayıları ve etkin sürüm aynı olmalı. İki V3 Sade programı yeniden derlenip kullanılan SPIR-V dosyalarıyla SHA-256 üzerinden karşılaştırılıyor. Araç yalnız CPU türündeki Vulkan aygıtını kabul eder.

[Ölçüm](evidence/contact.json) içinde `runs.base` ve `runs.alt` ayrı vekillerdir. `samples` anahtarı sahne, maske ve renk farkını içerir. `hist` anahtarındaki üç basamağın her biri aşağıdaki bitlerin toplamıdır. Her basamak ayrı bir renk kanalında 17 × (8 + değer) olarak okunur.

| Basamak | 1 | 2 | 4 |
|---|---|---|---|
| Güven | Merkez ≥ 0,999 | Bölge > 0,998 | İkisi birlikte geçiyor |
| Açılma | `g_new > 0` | `g_new >= 1` | `g_line > 0` |
| Önceki kare | Beş örnek okundu | Merkez değişti | En az bir çapraz komşu değişti |

Merkez güveni `joined` içinde kullanılan `now_at(g_place[0]).a` değerinin eşik sonucudur. Bazı gruplarda güven zaten 1 kabul edilir. Eşiğin altı güvenin sıfır olduğu anlamına gelmez. `g_new` göstergesi duvar satırı bulunamadığında uygulanan sıfırlamadan sonradır. Önceki kareden fark için herhangi bir kanalda yarım kodu aşma koşulunu kullandık. Yalnız mevcut yavaş hareket yolunda ve erken dönüş yoksa bu değerler hazır. Üçüncü basamak 0 ise fark ölçülmedi. `read_mismatch` ölçülebilen örneklerdeki merkez veya çevre bitinin giriş RGB’siyle uyuşmama sayısıdır.

`pairs` altında her sayı, birebir eşlenmiş 1.408 noktadan kaçında belirli bir göstergenin farklı çıktığını verir. `new_or_centre_pass` iki bitten en az birinin değiştiği noktaları sayar. `read_or_change` önceki kare okumasının varlığını da karşılaştırır. Bunlar yalnız belirtilen örnekler için ayrım sayılarıdır. Sınıflandırıcı başarısı, görsel kalite, gerçek oyun, eğitilmiş ağ veya fiziksel GPU süresi ölçülmedi.

## Tekrar

Depo kökünde yerel Vulkan 1.3 CPU sürücüsü, yükleyici, doğrulama katmanları, C++20, glslangValidator, spirv-val, Python 3.10 veya yenisi ve aynı derleyiciyle hazırlanmış V3 shader klasörü gerekir. Bu çalışma alanındaki yollarla komutlar aşağıdadır.

```bash
source /workspace/scratch/env.sh
V3DIR=/workspace/scratch/v3
python3 -B arastirma/sade-v4/odak/contact.py "$V3DIR"
```

[Betik](contact.py) V3 kaynak özetlerini önce ve sonra denetler. Derleme ve geçici kopyalar depo dışındadır. Linux işlemci bağı en fazla iki mantıksal işlemciye ve lavapipe çalışan sayısı bire ayarlanır. Başarılı tekrar yerel ölçüm dosyasını yeniler. Sonuçlar CI kontrollerine eklenmez.
