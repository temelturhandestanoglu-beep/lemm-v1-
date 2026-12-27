# Güncel artımla sınanan iki ölçüm · 3,00

İnce geometrideki ilk tanıda iki ayrı davranış çıktı. Geçmişi az olan parlak telde wall.own ile merkez ölçümü uyumlu. Duvarın diğer katkısı temiz eşe yakın. Kırmızı ve mavi yüzeyin sınırındaki en kötü 5×5 alanında duvar tahmininin kendi katkısı merkez ölçümünden uzak. Aynı telin ikinci yaşında önceki veri geçerli olunca duvar tahmini bozulabiliyor. Bu gözlem seçilmiş örneklerle sınırlı. Tüm geliştirme verisi üzerinde sınanmalı.

Keel'in düz yüzey aktarımını ve güvenilir ikinci yuvasını koru. Diğer merkezlerde wall_here tarafından zaten okunan katsayılar kullanılabilir. Birinci varsayım, ölçülen f ve önceki yüzey modeli a için karesel uyumsuzluğun karşılıklı işaret ve enerjiye göre küçük olması. Nicemleme ölçeği q=3/255², S=max(0,a·f). Uyuma ait oran U=(S+q)/(S+q+‖f−a‖²). Çevre desteği P=wall.pf, bilinen destek K=wall.known. Geçmişin açıklamadığı kısım G=1−g_used. Geçmişin kendisi veya zamanlaması değişmiyor.

- **Link**. min(P,K,U)>1/2 ve G>0 ise taze katkı merkezden, diğer katkı yüzey modelinden. En zayıf doğrulama bile iki seçeneğin eşit ağırlığından daha güçlü olmalı.
- **Couple**. Aynı destekle ikisini de modelin aynı yüzeydeki çiftinden al. Merkezin temel rengini koru. Ağın ölçtüğü yerel ayrıntı azalıyor mu ayrıca incele.
- **Oath**. Bağımsız kanıt varsayımını ve geçmişin ağır basmasını dene. P·K·U·G > (1−P) + P·(1−G) olursa Link gibi ölçülmeyen cevabı tamamla. Aksi durumda Keel denklemi değişmez.

Kabul edilen çifte önceki sağlama düzeltmesini ikinci kez ekleme. Bu bir fiziksel olasılık ölçümü değil, denenecek karşılıklı güven kuralları. Koyu alanda, harelendirilmiş örgüde ve ince çizgide ayrıntı kaybı, eşteki etki ve her yeni renk adımı önemlidir. Son gösterimde yumuşatma yok. Yeni doku veya geçmiş erişimi yok. Hiçbir girdi adı, sahne sayacı veya referans rengi uygulamaya verilmez.
