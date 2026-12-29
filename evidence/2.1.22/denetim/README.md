**2.1.22 korunuyor — N = 2 — Desteklenen yollarda iki bağımsız P2 doğrulandı. 2.1.23 için gerekli en az üç kök neden bulunmadı.**

**Kritik uyarı.** [GL-X64-01](OPENGL.md) Windows GDI Generic 1.1.0 sürücüsünde deneysel x64 OpenGL menüsü açıkken 2.1.22 ve 2.1.21'de üçer denemenin tamamında C0000005 ile süreç kaybına yol açtı. İki sürümde de modsuz ve menü kapalı kontrolleri geçti. Bu ortamda x64 OpenGL bağlantısını kullanmayın. Çizici 2.0 altını reddettiği için bu sonuç N dışında. Destekli OpenGL ve fiziksel kartta aynı çökme doğrulanmadı.

| Karar sorusu | Kısa yanıt |
|---|---|
| 2.1.22 nerede kararlı, nerede bozuluyor? | Doğrulanan kurulumlarda kullanıcı dosyaları korundu. DX11 ve DX12'de 20'şer açılış, iki DX9 yolunda üç tam tekrar geçti. Sade ayarının yeniden okunması ve isteğe bağlı OpenFG bekleme koruması belirli girdilerde bozuluyor. |
| Bellek kaçağı var mı? | [Gerçek süreli süreç ölçümleri](UZUN.md), [sahiplik ve geri dönüş](KAYNAK.md) ve [eski adreslerin saklanması](KOPRU.md) ayrı değerlendirildi. Sınırsız ürün kaçağı doğrulanmadı. RX 9070 XT VRAM'i ölçülemedi. |
| 2.1.21'e göre ne değişti? | İki P2 de eskiden vardı. Ortak sınamalarda yalnız 2.1.22'ye özgü, kullanıcıya etkisi doğrulanmış bir gerileme bulunmadı. Eski DX9 denetimlerinde kalan 268/4.628 beklenti ile önceki kurucudaki tr-TR sorunu güncel sürümde geçti. |
| Görüntü ve kare üretiminde ne ölçüldü? | [Sade 2,00](GORUNTU.md) için ikame ağda 2.211.840 konum birebir aynı. Boiling ve #503 WARP'ta, OpenFG ve XeMFG kararları denetimli girdilerle sınandı. Silver Optimized ve gerçek ekran zamanlaması ölçülemedi. |
| Otomatik denetim neleri yakaladı? | [Tek komutlar](../../../docs/DENETIM.md) hızlı, tam ve çevrimdışı inceleme sağlar. [Kapı](DENETLEYICI.md) 12 dizini ve 290 olumsuz denetimi, [oturum aracı](OTURUM.md) 152 senaryoda beklenen 90 kural çıktısını doğruladı. Özgün kapı üç bozuk ek tohum kopyasını kabul ediyordu. |
| GitHub'da öncelik ne? | [Sürüm, dallar ve geçmiş](GITHUB.md) eşleşiyor. Önce yayın sonrası DX9 sonucunu ve deneysel OpenGL sınırını ana belgede görünür kılın. Geçici çıktıların kanıt değerini saklama süresinden önce gözden geçirin. |

## Karar ve kanıt düzeyi

Kural 29 Aralık 2026 16.38.18 UTC'de testlerden önce sabitlendi. Özgün pakette veya aynı ürün kodunda beklenen davranışı, kullanıcıya ulaşan yolu, olumsuz testi ve kök nedeni gösterilen destekli P0, P1 ve P2 kusurları birer kez sayıldı. P0 0, P1 0, P2 2. Geçmişten devralınan kusurlar dahil. Birden fazla dil, çözünürlük, çarpan, iş ve olay tek kökten geliyorsa sayı değişmedi. Şüpheler, donanım yokluğu, destek dışı birleşimler, test ve belge sorunları dışarıda tutuldu.

| Kimlik | Tekrar, beklenti ve etki | Karar |
|---|---|---|
| [AYAR-01](YEREL.md) · [Windows kırmızı testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568168012) | [Config.cpp sayısal okuyucu](../../../OptiScaler/Config.cpp#L44-L47) ile yerel ayara bağlı yazıcı uyuşmadığında 1,25 veya 2,60 kaydedilip yeniden açılınca ağ ayarına 2,00 gidiyor. Her sürüm ve işletim sisteminde 9/24 yeniden açılış, 18/72 değer. Ekran dili tek başına yeterli koşul değil. | P2, N +1. 2.1.21'de de var. |
| [FG-01](FG.md) · [İki sürümün kırmızı testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52570445805) | [ll_antilag2.cpp 91–104](../../../OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp#L91-L104) beş zaman damgasını karşılaştırırken önceki hücreyi geç okuyor. 4×–6× açıkken 10 saniyeye sığan beş orta beklemenin ardından yeni istek açık kalıyor. Her sürümde aynı 45/445 başarısız sonuç. | P2, N +1. 2.1.21'de de var. |

Ürün yaması uygulanmadı. Standart Small, tek gerçek geçiş, Sade görüntü algoritması, zamanlama, eski oyun koruması, sürüm bilgisi ve paket aynı kaldı. 2.1.23 dalı, sürüm adayı, paket, taslak veya etiket oluşturulmadı. Yayımlama akışı çağrılmadı. Yalnız test, analiz, iş akışı ve kanıt dosyaları `work/lemmylevni-2.1.22-denetim` dalında tutuldu.

## Sabit girdiler

| Kimlik | Değer |
|---|---|
| [2.1.22 kaynak ve etiket](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/63312fbb6eed0e4ce8f803119dc171c88f5ac9be) | `63312fbb6eed0e4ce8f803119dc171c88f5ac9be` |
| [2.1.21 kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9532cdcd5d791e10b106ff6b1c886a3a044bd35a) | `9532cdcd5d791e10b106ff6b1c886a3a044bd35a` |
| [Dağıtılan tam ZIP](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.22/Lemmylevni-2.1.22-Tam-Kurulum.zip) | 392.057.798 bayt, 1.337 dosya, 1.336 içerik özeti ve liste. CRC ve SHA-256 doğrulandı. |
| ZIP SHA-256 | `5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759` |
| SHA256SUMS.txt SHA-256 | `244c68677e29b20adddaeda438fd06546c4296a219a3157c4e3b91fbf3ad56b1` |
| Geçmiş | [329 yol ve alanların sınamaları](degisim.tsv) tam Git geçmişinden. 136 ürün, 3 bağımlılık, 7 kurucu, 12 derleme/paket, 128 test ve CI, 43 belge ve kanıt. |

## Tekrar ve sonuç okuma

Aşağıdaki komutlar depo kökünde, her çalışmada yeni bir çıktı diziniyle kullanılır. [Sabit derleme bağımlılıkları ve örnekler](../../../docs/DENETIM.md) ile [ortam ve tohumlar](DENETLEYICI.md) birlikte verilmiştir.

```bash
D="$(mktemp -d)"
python3 -IB tools/denetim.py hizli --out "$D/hizli"
python3 -IB tools/denetim.py tam --out "$D/tam"
python3 -IB tools/denetim.py oturum ./gunlukler --out "$D/oturum"
```

`tam` belirlenmiş yazılım matrisini ve kanıt denetimlerini çalıştırır. Paket kimliği, yük, hata tekrarı ve donanım ölçümleri ayrı sınamalardır. Bu nedenle tam yazılım testinin yeşil olması, üç bağımsız kırmızı test grubunu kapatmaz. [Kurulum ve olumsuz paket denetimleri](DENETLEYICI.md#kurulum-ve-kullanıcı-dosyaları), [DX9 kapanış sırası ve aralıklı gecikme](DX9.md), [sahne ve API matrisi](GORUNTU.md), [süreç sayaçları](UZUN.md) ve [fiziksel ölçüm komutları](KAYNAK.md#fiziksel-bilgisayarda-veri-toplama) bu ayrımı korur.

Fiziksel kabulde öncelik RX 9070 XT, Silver Optimized, Sade 2,00. Aynı cihaz, sürücü, oyun, sahne, güç ve FPS sınırında en az beş dengeli 90 sn çifti gerekir. Kullanılabilir fiziksel çift sayısı 0. #503 için gerçek FPS −%1, en yavaş %1 −%2, P99 +%2 sınırları karara bağlanmadı. Oyun içinde ölçülemeyen CoD2, WaW, Cronos, klavye ve odak, gerçek ekran, VRAM, DRED ve destekli GL yollarını geçen işlere eklemedik.

## Başarısız Actions koşularının anlamı

| Koşu | Gözlem ve izleyen doğrulama | N |
|---|---|---:|
| [52567698819](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52567698819) | KAPI-03. Bellek sınamasında geçerli iptal sayacına yanlış alarm. [Kapı düzeltilip tekrarlandı](DENETLEYICI.md). | 0 |
| [52568168011](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568168011) | KUR-221. 2.1.21 kurulumu tr-TR'de başlayamadı. Önceki sürümü en-US kurup tr-TR'de yeni sürüme geçiş ayrıca doğrulandı. | 0 |
| [52568168012](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568168012) | AYAR-01, her iki kaynakta kırmızı. | 1 |
| [52569392375](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52569392375) ve [52572532076](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52572532076) | DX9-SURE-01, dört süre aşımı. DX9-SON-01, iki eski yarım kapanış. [Standart ve uzun tekrarlar](DX9.md) ayrı değerlendirildi. | 0 |
| [52570332371](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52570332371) ve [52570738267](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52570738267) | GL-X64-01. İlk x64 çökmesi ayrı sürümler ve üç kontrolle tekrarlandı. WARP görüntü karşılaştırması ilk koşudaki başka işte geçti. | 0 |
| [52570445805](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52570445805) | FG-01, her iki kaynakta kırmızı. | 1 |
| [52574606862](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574606862) | WARP-TEST-01, iki testte açık NR anahtarının biçimi. Ölçüm dosyaları oluşmadı. [İki düzeltme tekrarı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52574928052) geçti. | 0 |

İlk yayındaki [52561062029](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52561062029) denetim dalının dışında kalır. 13 işin 12'si geçti. [İlk kırmızı DX9 işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52561062029/job/162631673021) değişmeden saklandı. DX9-LOG-01 test okuyucusu düzeltmesinden sonra [üç bağımsız doğrulama](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52566828320) geçti. [72 olay](dx9.jsonl) ve [ikinci Ex zaman çizelgesi](DX9.md) erken yoklama ile son okumayı ayırıyor.

## Son ölçümler ve sayım

- [120 dakika kesintisiz yük](UZUN.md#120-dakika-sabit-yük) kurulu durumda 7.200,360 sn, 24.214 test karesi, 708 sayaç noktası. Düzenli noktalar arasında özel RAM −0,102 MiB. Sabit yükte altı kontrol ve kurulu seri sürekli artış göstermedi.
- [30 dakika değişken yük](UZUN.md#değişken-yük-bütün-tekrarlar-ve-nr-kontrolü) WARP'ta iki sürümün temiz kurulumlarında sürekli düşük test döngüsü sayısı verdi. NR kapalı denemeler modsuz aralığa döndü. Bu farkı oyun hızına taşımadık. 2.1.22'de üç sürecin birinde özel bellek artışı şüpheli, en çok +0,04349 MiB/dk. 2.1.21'de üç sürecin ikisinde de işaret var.
- [DX9](UZUN.md#dx9-istemci-ve-yardımcı) 2.1.22'de kip başına en az 21 ayrı doğrulanmış açılış ve kapanış. Ex yardımcısında üç tekrarda da pozitif medyan eğim var. İlk ve son nokta farkı −20,38 ile +11,94 MiB arasında. Bırakılmayan tahsis zinciri gösterilemedi. VRAM için ayrı fiziksel ölçüm gerekiyor.
- [30 bulgu ve gözlemin yapılandırılmış listesi](bulgular.json) kimlik, önem, N kararı, kanıt belgesi, varsa denetim düzeltmesi ve koşu numarasını içerir. Her satır bağımsız ürün arızası anlamına gelmez.

| Küme | Geçti | Kaldı | Atlandı | Açıklama |
|---|---:|---:|---:|---|
| Özgün ana ve izole iş | 26 | 0 | 0 | 15 ana, 11 izole. Koşullu 28 adım ayrı. |
| Özgün yayın ve ek iş | 12 | 1 | 0 | 41 atlanan adım, biri önceki hatadan kaynaklandı. |
| [Denetim dalı koşusu](kosular.tsv) | 27 | 9 | 0 | Tekrar denemesi ve çalışan koşu yok. |
| [Denetim dalı işi](isler.tsv) | 114 | 18 | 33 | 11 hızlı koşuda tam kapsam, ömür ve kapı çalışmadı. |
| [Denetim dalı adımı](adimlar.tsv) | 900 | 20 | 60 | 58 koşullu, iki NR kapalı başlangıcı engellendi. |
| [Yerel son tam matris](nihai.tsv) | 80 | 0 | 0 | 12 dizin ve ayrı 290 negatif kontrol. |
| [Yerel ek karşılaştırma komutları](cpu.tsv) | 79 | 1 | 0 | Eksik Slang ile kalan iş Actions üzerinde geçti. |
| Değişken yük sayaç serisi | 49 | 6 şüpheli | 0 | Diğer 11 seri belirsiz. Bu satır koşu durumunu ifade etmez. |

[70 Actions çıktısı](ciktilar.tsv) toplam 5.145.183 bayt. Kimlik, koşu, SHA, API özeti ve süre sonu kaydedildi. Bu liste [başlangıçtaki envanterden](GITHUB.md) ayrıdır. Özel yerel günlükler ve kişisel dizinler Git'e eklenmedi. Dosya özetli yerel kayıtlar ve büyük sayaçların zaman serileri burada, iş çıktıları ilgili GitHub koşularında tutuldu. Farklı seviyelerdeki satırlar toplanarak bir başarı oranı hesaplanmamalı.

Fiziksel donanımda **0 ölçüm çifti**. Sekiz alanda karar açık kaldı. Bunlar fiziksel VRAM ve GPU bütçesi, RX 9070 XT'de Silver Optimized çıktısı, gerçek FPS ve giriş gecikmesi, üç gerçek oyun oturumu (CoD2, WaW, Cronos), destekli x64 OpenGL sürücüsü ve fiziksel pencere/odak geçişleri. Kart olmadan fiziksel DRED, HDR ve gerçek sağlayıcı çıktıları da bu kapsamda ölçülemedi. Herhangi bir açık alanın iyi olduğu varsayılmadı.
