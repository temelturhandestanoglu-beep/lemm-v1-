# Odak • Sade V4 3,00

**V3 kullanımda kalıyor.** Sekiz serideki 31 adayın her birinde [ölçülmüş bir gerileme](evidence/all_regressions.json) var. 1,00 ve 2,00 yalnız kilit kontrolü olarak çalıştı. Bağımsız değerlendirmeleri 3,00 geçişinden sonra yapılacak. Üründe veya ayarlarda değişiklik yok.

## Settle örneğinde açılmanın ilk üç karesi

Tek bir adayın aynı testlerdeki sonuçları aşağıda. Küçük değer daha iyi. Sayılar örnekler üzerindeki ortalama hatalardır. Birimleri ve örnekleri farklı satırları toplamayın.

| Deney | Ölçüm | V3 | Settle |
|---|---|---:|---:|
| İşlemci, iki nesneyle 192 açılma | İlk üç karede iz | 2,5067 | 0,7670 |
| Aynı diziler | Dalgalanma | 3,8641 | 1,1730 |
| Yazılımsal Vulkan, düz koyu yüzey | İz | 0,09646 | 0,13528 |
| Aynı yüzey | Dalgalanma | 0,07458 | 0,13137 |
| Yazılımsal Vulkan, koyu doku | İz | 0,82018 | 0,68502 |
| Aynı doku | Dalgalanma | 0,64926 | 0,70580 |
| Witcher 3, 288 bölge | NVIDIA üçüncü çıktı hatası | 4,05875 | 3,35388 |
| Aynı bölgeler | NVIDIA ilk çıktı hatası | 7,61032 | 9,15277 |

[İki nesneli açılmada](RETURNING.md) üçüncü karede V3’ün temizlediği 130 koşulda Settle iz bıraktı. [Saç ve yapraklarda](RECOVERY-LONG.md) ilk açılma iyileşse de hiç kapanmamış yüzeyde 64 koşulun 60'ı kötüleşti. [Düz koyu yüzeyde](evidence/all.json) sekiz Vulkan koşulunda da dalgalanma arttı. [Tek sahnedeki JPEG karşılaştırmasında](STILLS.md) N3 için 70 bölgede hata arttı. N1 ve N3 ayrı hedefler. Bunlar eşlenmiş hareketli oyun çekiminin yerini tutmuyor.

## Hangi sonuç neyi gösteriyor?

- [Tekrar adımları ve kaynak kayıtları](REPLAY.md). Sekiz seri, iki vekil, 16 kabul edilmiş GitHub Actions kaydı ve yinelenen kontroller dahil 132.096 yazılımsal Vulkan karesi. [Yerel iki kaydın](LOCAL.md) V3 sonuçları arşivle birebir uyuşmadığı için puana katılmadı.
- [Sabit görüntü](STILLS.md), [renk bulaşması](TRANSFER.md), [yuvarlama](QUANT.md) ve [geçici değişimler](GRAD.md). 192 çizgi koşulunda sıfır yeni adım ölçülen Arc, genişletilmiş 2.304 koşulda renk karşılaştırmasında 72, boş yüzey karşılaştırmasında 126 yeni adım üretti.
- [Tarihsel değişim](INNOVATION.md), [eksik katkı](RESIDUAL.md), [ilk üç kare](RECOVERY.md), [iki nesneli bağımsız sınav](RETURNING.md), [uzun hareket](LONG.md). 43.200 karelik kamera dizileri üç seri için aynı. Tekrarlar bağımsız örnek sayısını artırmaz.
- [Gözlemin sınırı](SCOPE.md). Merkez bilgileri çakışan 1.024 çiftin 656’sında üç geçişli vekilin RGB8 cevabı farklıydı. Bu gözlem yalnız bu vekillere ve bu girdilere ait. Geçmişin kullanılabilirliğini ve aynı karedeki ölçümün güvenilirliğini ayrı sınamak gerekiyor.
- [Kaynak taraması](RESEARCH.md) ve [ilk deney planı](PLAN.md). Derlenmiş Settle için 674 okuma, 131 yazma ve 15 bariyer aynı kaldı. Statik matematik işlemi 10.754’ten 10.832’ye çıktı. Bunlar süre ölçümü sağlamaz.

Gerçek NVIDIA görüntü eşlemesi ve RX 9070 XT oyun deneyi eksik. Ortalama ve düşük yüzdelik FPS, kare süreleri, mikro takılma, giriş gecikmesi ve uzun oyun kararlılığı doğrulanmadı. Şimdiki sonuçlardan fiziksel GPU maliyeti veya sürüm kararı çıkarılamaz.

## Açılma sonrası inceleme

[Karşılıklı komşu desteği](PAIRS.md) dört ek CPU adayında renk ve tepe hatalarını birlikte çözemedi. [İkili Vulkan işaretçileri](GATE.md), düz koyu yüzeyde ilk açık karede Settle için gereken geçmişin hiçbir örnekte geçerli olmadığını gösterdi. Bu ayrım bir sonraki hesapta geçerli geçmiş gerektirmeyen ayrı bir açılma terimini sınamayı mümkün kılıyor.

[Açılma serisi](OPENING.md) geçmişi geçersiz olan yüzeylerde aynı karedeki artışlardan eksik olanı kestirdi. Dört adayın tamamında düz koyu zeminin dalgalanması 8/8 koşulda arttı. [Eğik yarıklarla eklenen yerel sınavda](DIAGONAL.md) yine 8/8 kayıp var. Bu sınavdaki 1.536 kare CI toplamına dahil edilmedi. [En kötü konumlar](WORST.md) kamera, yaprak ve iki nesneli açılma deneylerinde ayrı incelendi. Örneğin Settle’ın 42.480 karede RGB hatası azalsa da kamera duruşunda V3’ün renk farkı sabitken bir pikselde 20 kodluk renk sıçraması oluştu.
