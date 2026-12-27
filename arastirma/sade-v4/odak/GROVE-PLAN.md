# 19. seri tasarımı · Ortak parlaklık ve taşınan renk

Adaylara Ridge, bağımsız görüntü bölgesi veya hareket puanı verilmeden önceki karar. [Terim seçimi](SPARSEGREY.md) ve [sayısal adım kaydı](QSTEPS.md) bu deneylerin gerekçesidir. İlk düzey 3,00. [Ridge](RIDGE-SCENE.md) girdileri 02b0d0f kaydında sabit. Hiçbir katsayıyı bu sınavdan veya 288 ayrılmış bölgeden seçme.

## Sabit merkez

Yalnız [eğitim kaydının](evidence/sparsegrey.json) özeti e2409a49cc85f8172ec7a9a3160536105559a7b78ed5914de20f67c77cce414a olan sürümünü kullan. 7,46 ilk sınır ve 7,38 iç sınır. 7,38’de bütün yedi aşamayı geçen son birleşik çözümlerden 8 ve 16 terimi karşılaştır. 24 terimli çözümün sürekli N3 hatası 16’nın altına inmedi. Ek sekiz terim daha fazla matematik gerektirebilir. α = 1 için denenen uygulamalar X koşulunu sağlayamadı. Serbest α’nın bir koddan büyük sıçramalar oluşturma riski biliniyor.

s = Q−X, t = (Q−P)−(P−X), C(z) = z−ort(z). Birikimli düzeltme D(X,P,Q) = g(X,P,Q) × (1,1,1) + (α−1) C(s). g ve α−1 için doğrudan eğitimdeki 1/8192 adımlı ağırlıklar kullanılır. Shader ve NumPy tarafında yalnız seçilen ifadeleri, listedeki sırada hesapla. Üç kanallı ortalama almak için önce kırmızı ve yeşil toplanır. Shader’ın işlem sırasını sayısal sınavda ayrıca doğrula. RGB kutusu ve sınırlama sonrası kodlama Jasper ile aynı kalır.

## Eksik gözlem ve yanlış yüzey

Önceki [karşı katkı onarımındaki](supportmodel.py) kimlik kestirimi ve o fazın dirençli varyansı değişmesin. Gerçek P ve Q ile onarılmış P′, Q′ çiftini birbirinden ayır. c = 1−gap mevcut güven. P′ ile Q′ değerlerinin yasal aralıkları korunacak. İlk faz güncelse P′=P. İkinci faz güncelse P ve Q aynı miktarda kayacak.

    U = D(X,P,Q)
    V = kırp(Q′−Q + D(X,P′,Q′), alt, üst)
    A = U + ort(V−U)
    B = A + (1−c) C(V−U)

A, onarılmış çiftten yalnız ortak parlaklığı alır. B, güven azaldıkça bozuk gözlemdeki renk yerine yeniden hesaplanan renk yönünü taşır. Bu ikisi karşılaştırma için ayrı derlenir. B’nin ek terimi iki ağırlıklı tahminin kanal farklarına karşılık gelir. Çarpan etkinin tamamına uygulanmıyor. c = 1 iken V hesaplanmaz, A ve B tam U olur. c = 0 iken B tam V’ye eşittir. Kısmi güven kararsızsa B renk adımlarını artırabilir.

| Ad | Terim sayısı | Renk |
|---|---:|---|
| Reed | 8 | A |
| Willow | 8 | B |
| Larch | 16 | A |
| Alder | 16 | B |

Mevcut Jasper ortak hareket düzeltmesi c ile ağırlıklandırılarak eklenir. Aynı yasal renk izdüşümü uygulanır. Ek depolama payı ve ortak yuvarlama eklenmez. Ek geçmiş yazma, çıktı geri beslemesi, yeni komşu, V3 erişimi, yeni bulanıklaştırma veya kuyruk ayarı yok.

## Önceden belirlenmiş sınamalar

1. Sabit merkez için 96 bölgedeki seçilmiş eğitim sonuçlarıyla eşleştir. P = Q = X özdeşliği, faz değişimi, güven uçları, geçersiz geçmiş, bozulmuş geçmiş ve etkisiz ek girişleri denetle. c = 1’de eş adaylarda piksel düzeyinde eşitlik aranır.
2. Katsayıları ve dört adayı birlikte sabitle. Sekiz önceki sayısal bankayı koru. Yeni bankada ortancanın eşitlendiği kanallar, kök içeren terimler, tam sınır değerleri, kesme ve renk farkı taşıma noktaları olsun. Statik SPIR-V sayımları ve iki yazılımsal Vulkan işi ayrı kaydedilir.
3. Eski CPU sahneleri, 43.200 kare, iki çizgi kümesi, tek kod, gerçek NVIDIA kırpmaları ve Ridge birlikte raporlanır. Kesme karelerini fiziksel açılmadan ayır. Duruş, ilk üç kare, her iki faz, eksik ve tam güven, yumuşak ve sert doku, çizgi ve delik için toplam, yerel ve en kötü sonuçları V3 ve önceki adaylarla denetle. Kazancı bir adaydan diğerine taşıma.
4. Kayıp veya ölçülmemiş koşul varsa başarısız kabul et. 2,00 ve 1,00 için geçiş açma. Yazılım puanları fiziksel GPU oyuncu deneyimi yerine geçmez.
