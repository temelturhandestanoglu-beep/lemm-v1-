# Cut 33 · Ortak görüntüye iki farklı geçmişten geçiş

**İlk bağımsız sınav için önerilen ön kayıt.** Güç 3,00. [Üretici](cut33.py) giriş dizilerini, sıralarını ve zorunlu çağrı kontrollerini tanımlar. Henüz hiçbir tam dizi üretilmedi, yöntem seçilmedi ve çıktı puanlanmadı. Tam koşucu ile puanlayıcı ayrı hazırlanacak. Gelecekte tek aday, kontrol sırası, GLSL ve iki SPIR-V özeti, iki vekil ağ, üretici, çalıştırıcı ve ölçüm kuralları ilk gerçek girdiden önce sabitlenmeli. İlk açılıştan sonraki tekrarlar geliştirme verisidir.

## Araştırma sorusu

Kesmeden sonraki oyuna ait bütün girdi baytları eşitken daha önce görülen farklı renkler kaç kare boyunca görünür fark yaratır? Ortak hareket defalarca dönünce aynı çevrim konumundaki sonuçlar yakınsar mı? Son duruşta eski fark yeniden belirir mi?

[Uzun CPU deneyi](LONG.md) gerçek hareketle taşınan hatayı, [Ridge](RIDGE.md) geçmişi sıfırlanan kesmeyi, [Drift](DRIFT30.md) yeni açılan merkezleri altı yaş boyunca sınar. Cut 33'te farklı görüntü geçmişlerinden aynı diziye **bildirilmemiş bir kesme** yapılır. Ortak dizide birden çok örtülme, geri dönüş ve yeniden açılma vardır. Tüm iç bölge her karede izlenir. Yalnız son açılmada kalan pikselleri seçmek, erken ve tekrar eden etkileri gizler.

## Girdiler

224×128 piksel. Renk RGBA8, alfa 255, önceki konum eksi güncel konum biçimindeki hareket RG16F, derinlik R32F. Sabit kamera, solda koyu zemin, sağda taneli yüzey ve ince eğik çizgiler. Yarıklı levha yatay ve düşey birlikte hareket eder. Levha derinliği 0,375, zemin 0,875. Aynı zaman noktasında geçmişler arasında yalnız renk değişir. Örtücünün konumu, dokunun fazı, hareketi ve derinliği eşittir.

Ortak bölümde zaman `j=0…127`. İlk 96 karede 16 karelik hareket altı kez birebir tekrarlanır. Çevrim içi `q = j mod 16` ve `p = min(q,15−q)`. Levha merkezi (44+18p, 48+3p). Çevrimin ilk ve son konumu aynıdır. İlk karenin vektörü sıfırdır, sonraki çevrimlerin başında da sıfır kalır. Çevrim sınırında sıçrama veya sıfırlama yoktur. 96–127 karelerinde ilk konum ve bütün girişler sabittir. Son hareketli bölümün 95. karesi ile 96. kare aynıdır.

| Sıra | Kol | Önceki bölüm | Ortak bölüm |
|---|---|---|---|
| 1 | C · `cold` | Yok. Yeni durumla başlar | 128 kare |
| 2 | A · `a` | 32 kare sıcak renk | Aynı 128 kare |
| 3 | B · `b` | 32 kare soğuk renk | Aynı 128 kare |
| 4 | J · `join` | B'nin ilk 31 karesi ve A'nın son ön karesi | Aynı 128 kare |
| 5 | A′ · `repeat_a` | A'nın bütün geçmişinin bağımsız tekrarı | Aynı 128 kare |

Ön bölümde 16 karelik yol iki kez yinelenir. Levha merkezi (173−16p, 78−3p). Kesmede renk ve geometri değişir. Kareler arasında fiziksel eşleştirme yapılmadığı için ortak ilk karede hareket sıfırdır. J'nin son ön karesinde yalnız palet A'ya geçer. Bu kol eski farkın tümünü tek bir gecikme mekanizmasına atfetmeye yetmez.

## Sıfırlama, faz ve maliyet

[Fast217](../../../tests/fast217.cpp) ve [RenoDX sahne kodu](../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp) uyarınca her kolun ilk gerçek karesi sıfırlanır ve ağ 0, 1 sırasıyla iki kez çağrılır. Sonraki yerel kare i için tek çağrı ve yuva `i mod 2` beklenir. Hareket dokusu ve derinlik rehberi açıktır. Eksik doku, yapay güven, ara kare atlama veya özel sıfırlama komutu yoktur.

- C, 128 kare için `play` çağrısına gerçekten ilk kareden girer. Her yöntem öncesi konak durumları boşaltılır. C ilk koldur. Diğer dört kol aynı yöntem düzeneğinde kendi sıfırıncı karelerinden başlar. Her kolun `first=0` değeri sabittir. Ortak başlangıçta sıcak kolları ikinci bir `play` çağrısına bölmek geçmişi siler ve deneyi geçersiz kılar.
- Sıcak kolların ortak 0. karesi yerel 32. karedir. Yalnız yuva 0 çalışır. C'nin aynı görüntüsünde iki yuva çalışır. Bu yüzden C farkı hem başlangıç biçimini hem geçmişi içerir. C karşılaştırmasını saf eski geçmiş etkisi olarak sunmayın. Ortak 1. kareden itibaren çağrı sayısı ve yuva eşittir. 16 çift olduğundan ardışık çevrimler de aynı yuvada karşılaştırılabilir.
- `play33` yalnız gelecekteki Vulkan koşucusuna eklenecek C++ parçasıdır. Mevcut `lab.inc` içindeki sabit uzunluklu `run` yerine doğrudan `play` kullanır. `fixture()` içindeki `Length=160` hiçbir kol içinde aşılmaz. `instrument()` yalnız geçici `stage.inc` kopyasındaki geri çağrıya yuva ve sıfırlama kontrolü ekler. Ürün kodu değişmez.
- Ağ ve yöntem başına 4 × 160 + 128 = **768 kare**, beş ek ilk çağrıyla **773 ağ çağrısı**. İki ağ ve örneğin dört yöntemle 6.144 kare ve 6.184 çağrı gerekir. Bu örnek yöntem sayısını sabitlemez. Çözünürlük Drift alanının dörtte biridir. Dört yöntem örneği Drift'in toplam piksel-kare yükünün yaklaşık %22'sidir. Konak çağrıları, derleme ve eşzamanlama süreleri aynı oranda azalmayabilir. Çalışma süresi tahmini veya fiziksel GPU ölçümü yoktur.

## Karşılaştırmalar ve geçerlilik

1. **A ile A′** tüm 160 karede negatif kontroldür. Oyun girdileri, geri çağrı sayısı, yuva, sıfırlama, ağa gösterilen baytlar ve RGB8 çıktıları aynı olmalıdır. Uyuşmazlığı kaydedin ve nedensel yorumu durdurun.
2. **B eksi A** ortak dizideki ana karşılaştırmadır. Tek değişken kesim öncesi renk geçmişidir. **J eksi A** son ön kare eşitken daha eski renklerin kalıcı etkisini, **B eksi J** yalnız son ön kare değişince oluşan farkı inceler. İşaretli RGB farklarında `B−A = (B−J) + (J−A)` her kanalda tutmalıdır. Mutlak değer ve RMS bu biçimde toplanamaz.
3. **A, B ve J eksi C** temiz başlangıca uzaklığı ayrı gösterir. C tek başına kusursuz görüntü hedefi değildir. Bütün yöntemler kendi C çıktılarıyla karşılaştırılır. Farkları küçültmek amacıyla etkinin azaltılmasını başarı saymayın. Her kolda çıkış eksi oyun girdisi RMS ve mutlak renk değişimini ayrıca saklayın.
4. **Aynı kolun çevrimleri** arasında her q için önceki çevrim ve ayrıca ilk çevrimle işaretli farkı ölçün. Aynı baytlara farklı cevap, çevrimler arası değişimin göstergesidir. Aynı fazda 16 kare aralıklı farkı ardışık iki karedeki dalgalanmaya katmayın.

Her ağ, yöntem ve kol için sürüm 3 ve güç 3,00 doğrulanmalı. Aynı kolun oyun ve ağ girdileri V3 dahil bütün yöntemlerde aynı olmalı. Ortak bölümün oyun girdileri tüm kollarda aynıdır. Geçmişler farklıysa ağa sunulan ara görüntü de farklı olabilir. Kollar arasında bu farkı giriş eşliği ihlali saymayın. A ile A′ bunun zorunlu istisnasıdır.

## Önceden belirlenen ölçüler

- Tam kare baytları doğrulayın. Sayısal alan dış beş piksel hariç 214×118 merkezdir. Tüm koordinatlar ekran ve sabit dünya için ortaktır. Ortak kare 0 ayrı gösterilir. Sonra 1–5, 6–15, kalan her tam çevrim ve duruşun 96–103 ile 104–127 aralıklarını ayrı tutun. Hareket toplamı 0–95, duruş toplamı 96–127. Alt aralıkları ikinci kez eklemeyin.
- Her karşılaştırmada işaretli RGB8 farkından ortalama mutlak kanal hatası, RGB RMS, R−G ve B−G RMS, değişen merkez sayısı, bir ve iki kodu kesin aşan en büyük kanal olaylarını hesaplayın. Ardışık işaretli hatanın farkı için RMS kullanın. Ortak ilk karede zamansal adım yoktur. Önceki çekimden ortak kare 0'a fark almayın. 95→96 geçişini duruşa giriş, 96→97 ve sonrasını sabit bölüm olarak ayırın. Ölçüleri tamsayı payları toplayarak birleştirin.
- Her kare için en kötü piksel, iç bölgede tam kalan 5×5 pencere ve kare ortalaması ile V3'e göre aynı yerdeki kayıp ayrı verilir. Eşitlikte önce erken kare, sonra küçük y ve x seçilir. Yerel izde mutlak RGB toplamı, dalga ve renk için ilgili kareler toplamı kullanılır. V3'te iki karşıt renk sabitken yöntemde herhangi birinde bir kodu aşan yeni adımı her kol için ayrıca sayın. Bir kolun kazancı başka bir kolun kaybını örtmemeli.
- Duruşta ana farkın son görüldüğü kareyi, sıfıra ulaştıktan sonra tekrar belirdiği konumları ve hiç sönmeyen merkezleri ayırın. Son ölçümdeki sıfır, aradaki etkinin yokluğunu göstermez. Tekrar eden zaman ve adresleri bağımsız sahneler olarak saymayın.

## Kayıt sınırı

Şimdilik yalnız aşağıdaki denetimler uygulanır.

```bash
source /workspace/scratch/env.sh
taskset -c 3 python3 -B -m unittest -v test_cut33
taskset -c 3 python3 -B cut33.py | sha256sum
```

[Beş yapay sınama](test_cut33.py) geçti. CPU programı ve Vulkan parçası C++20 sözdizimi denetiminden geçti. Betiğin tek komut satırı çıktısı statik tarif ve kaynak kimlikleridir. Bu çıktının SHA-256 özeti `335f77406623edcb0d75f653aa1aadb5a5f463479b10262197e9b3ea5e377af9`. Bu plan metni ve gelecekteki yürütme kodu ayrıca sürüm kaydında sabitlenmelidir.

Aday sabitlendikten sonra CPU kopyasının üç düzlemde satır dolgularını ve C++ baytlarını `verify_inputs` ile karşılaştırın. Eşleşen anahtarlar, tam tekrar, ortak bölüm, renk dışındaki ön kare eşitliği ve durağan kuyruk doğrulanmalıdır. Vulkan kayıtlarını yöntem → kol → kare → y → x → RGB sırasıyla ve her blok için SHA-256 ile saklayın. Ağ ve yöntem başına 66.060.288 ham RGB8 baytı beklenir. Sonuç kaydından önce bağımsız yeniden puanlama yapılmalı. Bu plan bir ürün seçimi veya fiziksel oyun kanıtı değildir.
