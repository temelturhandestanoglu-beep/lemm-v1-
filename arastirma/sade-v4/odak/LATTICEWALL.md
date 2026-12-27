# Latticewall · Kayan çit ile karakterin ayrı izleri

[Bağımsız sahne](LATTICEWALL-SCENE.md) ve [üretici](latticewall_scene.py) değişmeden kullanılır. [Ölçüm](latticewall.py) ile [testler](test_latticewall.py) yalnız 3,00 düzeyini kapsar. Bough için CPU vekilinde sadece gösterim hesabı vardır. Hazel ile Holly, Aspen ile Rowan ikilileri sıfır ve tam güvende aynı sonucu vermelidir. Test bunu her karede denetler. Kısmi güvende Holly ve Rowan ek düzeltme yapabilir. Zaman ve kenar ölçülerine önceki karenin ve komşuların farkları da girer.

## Düzen

Ana görüntüde karanlık duvar önündeki parlak ince çit sağa, gerisindeki karakter sola kayar. `event` iki nesneyi de içerir. Karakter çıkarılınca `fence`, çit çıkarılınca `actor` kalır. Her biri kendi yüzeylerinin hareket vektörlerini ve kendi geçmişini kullanır. Her akışta 32 koşul, 848 kare, 620.736 piksel ve 203.040 puanlanan merkez vardır. İlk dört kare ile kenardaki beş piksel ölçüme girmez. Dört farklı görüntü dizisi iki ağ vekili, iki başlangıç fazı ve iki hareket rehberiyle tekrarlanır.

[Prism](prism.py) ile aynı CPU hesabında hedef, güncel görüntüye [aynı vekilin](../koruma/quiet/quiet.py) art arda üç kez uygulanmasıdır. İki katkı geçmişten ayrı örneklenip güvenle çarpılır. İlk faz güncel merkezi, ikincisi güncel merkez ile eldeki ilk katkının sınırlandırılmış toplamını işler. Eksik katkı okunurken güncel artışın 0,6 × (1 − güven) katı eklenir. Geçici ek ve gösterilen çıktı geçmişte saklanmaz.

Gösterim girdisi sırayla X, P, Q, boş alan, faz, karşı geçmiş, kendi geçmişi, güven, 1 − güven ve rehber vektöründen oluşur. Adaylar geometrik maskeleri, eş görüntüleri, üç geçişli hedefi veya V3 çıktısını almaz. İlk iki puanlı karede boş alana yapay değer konması sonucu değiştirmemelidir. V3 en son hesaplanır. Aynı koşulda on girdinin SHA-256 toplamı tekrarlandığında gösterim hesabı yeniden kullanılabilir. Yapay değer denetiminde her seferinde yeniden hesaplanır.

## Ölçüler

- Ham değerler 255 ile çarpılır. FP16 → RGB8 hattında çıktı ve hedef ayrı ayrı önce FP16’ya, sonra en yakın tam koda yuvarlanır. Tam ortada çift kod seçilir. RGB mutlak kanal hatasının ortalaması, RMS kare ortalamasının kareköküdür. Zaman, işaretli hatanın doğru vektörle taşınan önceki hatadan farkının RMS değeridir. Renk R−G ve B−G farklarını, Y ise 0,2126 / 0,7152 / 0,0722 ağırlıklı parlaklığı izler.
- Kenar hatası sağ ve alt komşu farklarından hedef farkı çıkarılarak hesaplanır. Kayıp ile ek mutlak kenar genliğindeki azalma ve artışı, solma ile artış merkezdeki en yüksek ve en düşük kanal arasındaki farkın hedefe göre değişimini ayırır. Kenarlarda içerdeki komşu çifti sayısı, diğer ortalamalarda merkez sayısı ağırlık olur. RMS için kareler ağırlıklandırılır.
- Karakter etkisi `event − fence`, çit etkisi `event − actor` ile bulunur. Doğrudan iz (`actor_trail`, `fence_trail`) eş çıktılar arasındaki ortalama mutlak RGB farkıdır. Kullanılan her noktada iki ham merkez birebir aynı olmalıdır. Komşu farkları üç geçişli hedefi değiştirebildiğinden, `pair_error` ve `pair_colour` hesabında iki hedefin farkı da işaretli değerden çıkarılır.
- `clear` açık duvarı, `reveal` duvar hareketi izlenince yeni açılan noktaları gösterir. Kendi sütunu karakterde `actor_reveal`, çitte `fence_reveal` kümesidir. Ortak sütunu iki kümenin 744 noktalık kesişimini verir. Diğer sütunu karakter eklenirken yalnız telin göründüğü, çit eklenirken telin yeni açtığı karakter noktalarını seçer. `open0/1/2` sabit kamerada üç kare boyunca açık kalan aynı 7.448 merkezi izler.
- `halt1` ve `halt2` kameranın iki ani duruşu, `restart` yeniden kaymaya başladığı karedir. Karakter ve çit her iki frende de hareket eder. Son sabit bölümde (`final`) önceki kare ile güncel görüntü aynı olmalıdır. D doğru, B bozuk rehberi belirtir. Her ikisinde de `full_wrong` aynı tam güvenli 52.960 noktayı kullanır. `full_lost` doğru rehberin baskın yüzeyden en az yarı pay getirdiği ve bozuk rehberin hiç pay getirmediği 1.520 noktadır.
- Yeni RGB veya renk adımı için V3’ün adımı sıfırken adayın en büyük mutlak farkı bir kodu aşmalıdır. Karşılaştırma payı 10⁻¹⁰ koddur. İz adımları iki ardışık karede aynı ekran adresinde açık olan duvarda eş çıktı farkının değişimini ölçer. Son sabit bölümde akışın doğrudan çıktı adımı ayrıca ölçülür. Yeni alan için V3’ün en yüksek mutlak eş farkı en fazla iki kodken adayınki ikiyi aşmalıdır. Önceki deneylerin eşikleri korunur.
- [Kayıtta](evidence/latticewall.json) ana olay kökte, eşler `actor` ve `fence` altında tutulur. Her `peaks` dizisi sırasıyla ölçüyü, aynı yerdeki V3 ve yöntem değerlerini, koşul indisini, kareyi, x ve y’yi verir. `_growth` en büyük yerel artışı arar. İndisler sıfırdan başlar. Karelerde seçilen merkezlerin RMS hatası kullanılır ve adres (−1, −1) olur. 5×5 pencerede önce işaretli hataların kanal ortalamaları, ardından bunların RMS değeri hesaplanır. Pencerenin merkezi maskeyi belirler.

Bu küçük sentetik sahnede tek vektör karma pikselin bütün yüzeylerini izleyemez. Gerçek ağ, oyunun güven kestirimi, hareketli NVIDIA karşılaştırması, donanım hızı ve duvar katmanının etkisi ayrı inceleme gerektirir.

## Tekrar

```sh
source /workspace/scratch/env.sh
taskset -c 2 python3 -B test_latticewall.py Arithmetic -v
taskset -c 2 python3 -B latticewall.py --check
taskset -c 2 python3 -B test_latticewall.py --case 36x24/30/fine/1/broken
taskset -c 2 python3 -B test_latticewall.py --report
taskset -c 2 python3 -B test_latticewall.py -v
```

`--check` tüm ölçümü tekrarlayıp kayıtla birebir karşılaştırır. `--case` seçilen koşulun üç akışını, özetlerini ve bu koşuldan gelen tepe adreslerini tekrar hesaplar. Kayıt ilk kez `latticewall.py` ile oluşturulur.

## Tablolar

Ham tablo dışındaki değerler FP16 → RGB8 hattındadır. Koşul adında boyut, kare/sn, ağ vekili, başlangıç fazı ve rehber sıralanır. Aynı nokta karşılaştırmasında kısmi güven satırları çift içindeki değişimi verir. Tam güven alt gruplarında çiftin ilk üyesinin farkı yeterlidir.
