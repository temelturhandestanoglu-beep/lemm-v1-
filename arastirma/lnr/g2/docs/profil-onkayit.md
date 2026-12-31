# G2 profil deneyi, ön kayıt P1

Kilitli adayların geometrik koruma tanısı. Bu deney eğitimden ve kör sınavdan bağımsız, işlem gerektirmeyen temiz girdiler üretir. X = T. Hedefteki geçerli hareket ve silueti korumak gerekir. Model güncellenmez. Tek bir analitik şerit ailesi vardır. Eşikler ve modeller sonuçlara bakılarak değiştirilmez. F, s32, A1, aynı yapıyla yeniden eğitilmiş refit, 12 katsayılı renk ve ham giriş aynı dizileri işler. Ağırlık ve girdi özetleri saklanır.

## Kaynak ve örnekleme

Kendi ürettiğimiz 20×48 doğrusal Rec.709 RGB görüntüde uzun eksende merkez c = 22 + s. Birbirini izleyen kaymalar iki kare 0, çeyrek adımlarla 0,25’ten 4’e, aynı adımlarla 3,75’ten 0’a ve son bir kare 0. Toplam 35 kare. Düşey hareket için görüntünün devriği alınır. Yatayda ve düşeyde dört tam piksel hizası, alt piksel fazı, yön değişimi ve duruş gözlenir. Piksel merkezleri tam sayı. Enine ilk ve son dört satır değerlendirme dışı. HUD, rastgelelik, harici görüntü ve geçmiş yoktur.

Şerit eksenine dik uzaklık d = |x−c|. Karışım q = sınırla(0,5 + (w/2−d)/r, 0, 1). Renk B + q(A−B). Kesintisiz hedefin yarı yükseklikteki genişliği w, sol ve sağ %10–90 geçişleri 0,8r, merkezi c ve alanı w’dir. Bu bir çizim tarifi olup fiziksel malzeme veya lens modeli değildir.

| Denetim | B fon RGB | A şerit RGB | w | r |
|---|---|---|---|---|
| Ten benzeri koyu sınır | .56 .30 .19 | .10 .055 .036 | 2.25 | 1 |
| Ten benzeri dudak sınırı | .23 .105 .075 | .32 .035 .042 | 3.5 | 2 |
| Saç, açık fonda ince tel | .73 .68 .59 | .025 .014 .009 | 1.25 | 1 |
| Saç, koyu fonda karşı ışık | .012 .016 .025 | .81 .64 .43 | 2 | 1 |
| Kumaş, iplik | .08 .13 .19 | .39 .54 .73 | 1.5 | 1 |
| Kumaş, kıvrım | .36 .16 .05 | .12 .035 .018 | 5 | 3 |
| Metal, dar parlama | .08 .09 .12 | .995 .97 .93 | 4 | 2.5 |
| Metal, geniş parlama | .08 .09 .12 | .67 .69 .72 | 9 | 7.5 |
| Taş, çatlak | .19 .17 .13 | .006 .005 .004 | 1.5 | 1 |
| Taş, temas gölgesi | .061 .055 .048 | .004 .003 .002 | 4.25 | 2.5 |
| Bitki, alt piksel uç | .48 .59 .72 | .035 .19 .019 | .75 | .5 |
| Bitki, geçirgen kenar | .48 .59 .72 | .27 .44 .39 | 2.5 | 1.5 |

## Ölçüm

* Maske hedeften gelir. Her satırda d ≤ (w+r)/2 + 5 olan bölgede RGB mutlak hata, kanal kırpması, parlaklık hatası, normalize şekil hatası ölçülür. q=0 dış ve q=1 iç düz piksellerde yöntemle ayrı işlenmiş düz renge göre parlaklık farkının pozitif ve negatif tepeleri, ayrı ayrı 0,001 aşan alanları ve kroma sızıntısı ölçülür. Düz renkteki ton ve siyah düzeyi kaymasını da saklarız.
* Her model aynı boyutta iki bağımsız düz B ve A karesi işler. L parlaklık. Çıktı düzeylerini (L(Y)−L(B′))/(L(A′)−L(B′)) ile kalibre ederiz. Karşıtlık yön değiştirir veya büyüklüğü 0,01 altına inerse ilgili ölçü geçersizdir. Örneklenmiş T de kendi düz renklerini kullanır. Bu sayede sırf renk değişiminden doğan geometrik yanılgı azalır. Ölçüm birimleri doğrusal RGB, boyutsuz oran veya pikseldir.
* Her satırda %10, %50 ve %90 düzeylerini geçen en dış sol ve sağ kesişim doğrusal ara değerle bulunur. 1e−6 içindeki sayısal sapma tam eşit sayılır. %50 kenarları, orta noktası, genişliği ve iki ayrı %10–90 geçişi ölçülür. Negatif kısmı sıfırlanmış normalize sinyalin toplamı ve ağırlık merkezi de ölçülür. Ölçülen T ve kesintisiz tarif arasındaki farkı ayrı veririz. Yalnız Y−örneklenmiş T farkını işleme hatası sayarız. Örneklenmiş hedefte bile tanımsız olabilen kesişimleri sıfırla doldurmayız. Hedef, ortak destek, kayıp, fazladan kesişim ve toplam satır sayılarını veririz.
* %50 üzeri bağlı aralık sayısının artması çift kenar belirtisi. Tepe karşıtlığının aynı T satırına göre yarıdan aşağı inmesi ciddi ayrıntı kaybı. Geçerli ardışık satırlarda merkez hatası ve genişlik hatasının kare farkı titreşim göstergesidir. Bu hareket sırasında her satır aynı şerit kesitini izler.
* Yöntem, şerit ve yön düzeyinde işaretli fark, mutlak ortalama, mutlak tepe, faz ve paydaları saklarız. Ana tanı sınırı konum ve geçiş genişliğinde 0,1 piksel. Yarı yükseklik genişliğini de aynı sınırla ayrıca işaretleriz. Doğrusal ortalama hata ve alan kötüleşmesi sınırı 0,001. Tepe, geçersiz ölçü ve ortalamayı birbirinden ayırırız. Geçerli piksel asgarisi 64, bağımsız sahne asgarisi 8. Bu tek ailenin fazları, renkleri, satırları ve yönleri bağımsız sahne değildir. Kalite kabulü, kimlik korunumu, fiziksel malzeme kalitesi, oyun veya Silver sonucu çıkarılmaz.
* Önce kimlik, kaydırma, bulanıklaştırma, silme, çiftleme, kademeli parlak ve koyu hale ile kalibrasyon kaybı kontrolleri çalışır. G2 ağırlıklarıyla ölçüm bundan sonra yapılır.
