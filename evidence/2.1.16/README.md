# Lemmylevni 2.1.16 · Yayın doğrulaması

19 Aralık 2026 · [Tam kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.16/Lemmylevni-2.1.16-Tam-Kurulum.zip) · [Kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/1a44bfe290282808d79ccdfa20b86d04b3a36e81) · [2.1.15 ile karşılaştır](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/lemmylevni-2.1.15...lemmylevni-2.1.16)

**Lemmylevni-2.1.16-Tam-Kurulum.zip** · 416.309.342 bayt · SHA-256 `8c4e26aa0e1f3637a2d6592381d204520b5cf6f3e5512ead1b16517217d95775`

## Yayın sonrası oyun kayıtları

[RX 9070 XT oyun analizi](oyun-analizi/README.md) ve [ölçüm tabloları](oyun-analizi/olcumler.json) yayımlanan çekirdekle 19 Aralık’ta oynanan dört oyunu kapsıyor. Cronos’ta 74 biçim geçişi ve en az 64 tampon yeniden kullanımı görüldü. İki DX9 oyununda toplam 63.600 aktarım ölçüldü. Black Flag Resynced’de NR ve XeFG’nin başlangıç davranışı kaydedildi. Bu kayıtlar aşağıdaki yayın öncesi testlerden ayrı değerlendirildi.

## Testler

[Derleme ve kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50524996674) ile [yayın çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50528764335) tamamlandı. GitHub’daki tek tam kurulum ZIP’i indirildikten sonra üretilen dosyayla karşılaştırıldı. `kaynak/2.1.16` ve `lemmylevni-2.1.16` aynı kaynak kaydında.

- 32 ve 64 bit Windows kurulumları, 2.1.15’ten yükseltme, bozuk paketlerin reddi, arşiv bütünlüğü ve iki Mochizuki modeli kontrol edildi. Önceki paketin INI ayarları sürüm satırı dışında korundu. XeFG, XeLL ve AMD FG dosyaları aynı. OpenFG ve OpenSR aynı kaynaklardan yeniden derlendi, ikili dosyaları farklı.
- Kurulum ağacında 2.468 dosyanın 2.455'i 2.1.15 ile aynı, 13'ü değişti. Eklenen ve kaldırılan dosya yok. İki model ve 32 Frame Reuse programı dahil 2.088 NR dosyası korundu. ZIP içindeki 1.605 kaydın CRC denetimi geçti. Derleme ve yayın işlerinin dosya listesi özeti aynı (`SHA256SUMS.txt` SHA-256 `d00fec156ff8466a9b551ecbb6ff6bfdadf6d7602182ed267087142d603e366e`).
- 1440p ve 4K görüntü yolları WARP ile, RenoDX kopyalarının sonucu yazılımsal Vulkan ile denetlendi. Bunlar gerçek Radeon ve oyun ölçümü değildir.
- [Ayrı biçim denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50524996530) başarısız oldu. Önceki denetimle aynı 62 dosya bildirildi. Korunan dosyalara toplu biçimlendirme uygulanmadı.

## Ölçüm sonuçları

- [Vulkan yazılım aygıtında](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50524996674/job/155899417555) RenoDX aktarım yollarında karşılaştırılan 15.747.480 pikselde fark bulunmadı. Ayrıca 500 sentetik oturumda 1.000.000 tampon geçişinden 364.412'si yeniden kullanıma uygundu.
- [WARP ve işlemci testlerinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50524996674/job/155899417888) 96 ayrıntı denemesinde 308.384 işaretli RGB geçişi aynı kaldı. Geç alınan kareler, HUD ve geçmiş sıfırlama için 96 karelik kaynak testi geçti.
- [Microsoft Basic Render Driver ile DX9 testinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50524996674/job/155899417887) 120 eşleşmede yakalama süresi farkının medyanı 1440p’de 2,605 ms, 4K’da 5,675 ms oldu. Doğrudan okuma bu koşuda daha hızlıydı. Önceki koşularda farkın büyüklüğü değişti. Bu değerler fiziksel karttaki GPU süresini veya giriş gecikmesini vermez.

## Kullanıcıya etkisi

| Alan | Beklenen sonuç ve sınır |
|---|---|
| [Mochizuki NR](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.16/evidence/2.1.16/gpu-frame-warp.md) | Uygun RenoDX yolunda 3840×2160, 32 bit iki yüzey kopyası atlanır. Kare başına 126,56 MiB mantıksal okuma ve yazma azalır. Bu değer VRAM tasarrufu veya FPS artışı değildir. |
| [Cronos](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.16/evidence/2.1.16/cronos.md) | Yeterli bellek ve tamamlanmış işlerle 29 biçim değişiminde 30 yerine 2 set oluşturuldu. Bu, denetimli bir senaryodur. İkinci set için en çok 200 MiB tahmini bütçe kullanılır. |
| [DX9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.16/evidence/2.1.16/dx9.md) | Aktarım süreleri kaydedilir. Bir ara kopyayı kaldırabilen deneysel doğrudan okuma kapalıdır. |
| [Ton ve renk](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.16/evidence/2.1.16/renk-ayrinti.md) | Desteklenen 8 ve 10 bit SDR’de isteğe bağlı ortak RGB kaydırması kullanılır. Doğru veya çelişkili pikseller düzeltmeyi engelleyebilir. Hızlı değişen karelerde parlaklık değişimi mümkündür. |
| [Profil geçişi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.16/evidence/2.1.16/profil.md) ve [kare kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.16/evidence/2.1.16/kare.md) | Eski tercihler korunur. Uygun 8 bit SDR karede oyun, ham NR ve son görüntü yerel olarak karşılaştırılabilir. |

[Karma sahne deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.16/evidence/2.1.16/bolgesel.md) yalnızca araştırma kodudur. Frame Warp pakette bulunmaz. XeFG çarpanı, kuyruk, VSync ve gecikme ayarları değiştirilmedi. RX 9070 XT’de iki sürüm arasında aynı sahnede performans karşılaştırması yapılmadı.
