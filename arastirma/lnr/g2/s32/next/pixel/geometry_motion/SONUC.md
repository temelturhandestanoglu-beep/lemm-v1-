# D16 ve yansıma düzeltmeli D37

**Karar açık testlerde KALDI.** Neverball 1.6.0, Linux x64, Mesa llvmpipe. Tek model gerçek X, D, V alıp arayüzden önce Y üretti. Varsayılan kapalı. D16 ve sonraki D37 için ayrı kaynak paketleri var. Karar kaydı D16 üzerinde donduruldu. 62 eğitim denemesi ve 66 yeni test tamamlandı. Eski ağacın 75 testi ayrı temiz kopyada geçti. D16 için oynanabilir yakınlaşma ve kabul sonuçları yanlış. D37 de açık vetolarda kaldı.

| Koşul | D16 | Gerekçe |
|---|---|---|
| A | GEÇTİ | 0747eb34 tabanından 1.708 korunan dosya ve mod, aynı öğrenci ve çalışma kaydı |
| B | KALDI | İlk veto ray2 genel ve hareketli aydınlatma. D/V birlikte kanıtlanamadı |
| C | KALDI | G32 yaş ve yön vetoları, koyu sahneler, yanlış örtücü ve zamansal hatalar |
| D | KALDI | Canlı görünür ama açık oyunda L ve iki normal sınır aşıldı |
| E | KALDI | Görüntü ve oyun başarısız. Donanım ve kurulum da doğrulanmadı |
| F yakınlaşma | ÖLÇÜLMEDİ | Yetkili gerçek çift sayısı sıfır |
| F tam görünüm | ÖLÇÜLMEDİ | Aynı nedenle oran hesaplanamaz |
| G | ÖLÇÜLMEDİ | Fiziksel RX 9070 XT yok |
| H | ÖLÇÜLMEDİ | Windows x64 PowerShell 5.1 üzerinde kurulum ve geri alma yok |

## Son dünya çıktısı

P07m doğrulanan başlangıçtı. Sıfır ek katkıda özellik, düzeltme, kırpma öncesi ve sonrası renk ile RGB8 eşitliği test edildi. P20 öğretmen başlangıcı yapılmadı. Hedefler eğitimde. Oyunda iki katmanlı renk gövdesi ve geometri kolu tek dosyadan çalışıyor. Ayrı R modelleri çalışma yoluna girmiyor.

| FP32, düşük daha iyi | P07m | D16 | D37 | Sınır veya referans |
|---|---:|---:|---:|---|
| ray2 genel | 0,033392 | 0,033885 | 0,033882 | R42 0,031583 |
| ray2 hareket | 0,026703 | 0,027091 | 0,027273 | R42 0,023855 |
| ray2 metal | 0,102635 | 0,105052 | 0,102342 | P07m ve R52 |
| ray2 taş | 0,027361 | 0,028835 | 0,028230 | P07m, R52, S32 |
| Light32 düz 2 | 0,000755 | 0,000936 | 0,001017 | R50 0,000545 |
| Düz 3–6 | 0,000591 | 0,000779 | 0,000738 | R50 0,000608 ve P07m |
| Düz 7+ | 0,000102 | 0,000162 | 0,000135 | R50 0,000415 ve P07m |
| Ters 2 | 0,005075 | 0,004102 | 0,003206 | R52 0,000169 |

D37 FP32 metalde P07m ve R52 ortalamalarını geçti. Birlikte başarı yok. D16 en kötü ters 2 tripod-0 0,014556, tepe 0,427543. D37 mill-0 0,014431. sRGB8 ters 2 P07m 0,005106, D16 0,004220 ve D37 0,003299. D16 ile D37 her iki geometri düzeninde 10.080 P1, 18 basamak ve 74.830 sıralı kenarı geçti. Kayıp, ek, ayrılma ve şerit kaybı sıfır. D16 kimlik sahnelerinde 109 FP32 ve 110 sRGB8 ihlali var. D37'de 109 ve 109. İkisi de 32 koyu koşulda başarısız. D16'nın eş güç katsayıları açılmış kümelere aktarılamadı.

## D ve V gerçekten kullanıldı mı?

Sekiz açık analitik ailede aynı ağırlık müdahalesinde D16 için hareketli nesne V kazancı 0,002229, %95 aralık [0,000627, 0,004193]. Açılan alanda 0,000025 [−0,000190, 0,000223]. Sınırda D 0,000590 [−0,000415, 0,001463]. Yeniden eğitimde Light32 D katkısı 0,000274 [−0,000057, 0,000583]. V karşı eğitiminde yetersiz aile desteği var. D37'de V nesne 0,001283 [0,000455, 0,002257], D kenar −0,000794 [−0,001622, −0,000008]. Tek bir hareketli nesne kazanımı yetmiyor. D16'nın analitik görünürlük kesinliği ray2, Light32 ve field için sırasıyla 0,684, 0,745, 0,550. Ayrı öğrenilmiş görünürlük denemesi dört genel geliştirme ortalamasında %95'i geçti ama karışık bölgeleri geçemedi. D16 veya D37’ye eklenmedi.

D16 Centrifuge kaydında yalnız kamera kullanılsaydı dönen topta en kötü ağ p95 hatası 41,0621 piksel, hareketli platformda 6,8113 ve dönen katı cisimde 17,5520 olurdu. Tam hareketin bağımsız FP64 kontrolünde tüm kare p95 0,000169 piksel. D16'nın yansıma hatası Bumperoo'da 230 örneği etkiledi. Ayrı çift tampon tanısının yeni pozlarında 207 uyuşmazlığın tamamı giderildi. 166 görünür piksel eski girişten en az iki kod ayrıldı ve yeni hesapla eşleşti. D37 aynı maskeyi tek geçişte kullanır. City'de hâlâ yetersiz yüzey kapsamı var.

## Oyundaki hata

Her satır kendi oturumunun aynı an ve aynı X üzerinde yakalanmış hedefini kullanır. F ve eski öğrenciler çevrimdışı kontroller. Y o satırın canlı modelidir. Aşağıdaki her sütun için en fazla +0,001. Eşikler üç standart seviyeden ölçülür. Atrium ve Climb ek hareket dizileridir.

| Aday, 30 kare | T−X farkı | L−X farkı | Taa−X farkı | Taa−F farkı |
|---|---:|---:|---:|---:|
| D16 | +0,000484 | +0,007027 | +0,006941 | +0,007238 |
| D37 | −0,000408 | +0,001477 | +0,001093 | +0,001325 |
| D38 | −0,000214 | +0,001260 | +0,001451 | +0,001642 |

D37 tam ışık hedefinde 0,020740→0,020332. Diğer üç koşul kaldı. 30 karenin hiçbirinde D/V uyuşmazlığı yok. D38 74. sunumda uyuşmazlık verdi. Oturumlar arası kamera zamanı değiştiği için daha düşük bir farkı salt eğitim kazancı saymıyoruz.

| D37 normal ışık, uygun karelerin ortalaması | Piksel | X | P07m | Canlı Y |
|---|---:|---:|---:|---:|
| Gölge | 9.065 | 0,002245 | 0,009238 | 0,003434 |
| Metal | 17.854 | 0,034550 | 0,038166 | 0,036857 |
| Taş, ayrıca Museum | 54.806 | 0,004463 | 0,007567 | 0,007479 |
| Hareket | 166.743 | 0,006915 | 0,014916 | 0,010200 |

D16 ve D37 ayrı 168 oyun sunumunda 150 etkin, 18 kapalı, üç F3 ve sıfır atlama. HUD sonrası en düşük merkez değişimi sırasıyla 9.917 ve 5.867 piksel. D37 1080p ve 1440p için 280.419 ve 384.715 merkez pikseli. CPU sapması iki boyutta en fazla bir kod.

## Donanım ve gerçek görünüm

D16 yazılım tanısında tekrarlanan fizik adımları dahil süre başına ilerleyen sunum sayısı 320×180 kapalı 81,40 ve açık 15,25. İlerleyen aralıklarda p99 16,98 ve 319,51 ms. 1080p kapalı 6,454, açık 0,255. 1440p kapalı 3,559, açık 0,160. İki yüksek boyutta açık üç aralıktan yalnız biri ilerledi. D37 için yalnız yüksek boyutun işlevi ölçüldü. Bunlar fiziksel GPU zamanı veya oynanabilirlik kanıtı sağlamıyor. Hedef kartın iki boyutta FPS, p99, %1 düşük, takılma serileri, girişten ekrana gecikme, VRAM ve iki uzun koşusu eksik.

Gerçek Silver’a mesafe hesaplanmadı. İki sentetik süreç, yerel oyun akışı ve kayıt ön kontrolü [referans çalışmasında](reference/README.md). Sekiz yapay gizli ışık çiftinde renk, geometri ve geçmiş özdeşken hedef farklıydı. Bu örnekler için ortalama L1 alt sınırı 0,025955. Diğer ailelere veya Silver’a genellenemez.
