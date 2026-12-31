# A5 geliştirme ölçümü

[Protokol](maliyet.md) · [20261231T095945Z-cost-ca7080a7](../evidence/cost.json)

A, her satırda aynı donmuş A1'dir. Geliştirme sahnelerinde A1'in RGB MAE değeri 0,011436, doku hatası 0,003325 ve kare başına evrişim maliyeti 1.179.648 MAC oldu. Aşağıdaki değerler üç tekrarın 480 ölçümünden hesaplandı. Süreler milisaniye, giriş ve çıkış 64×64, betik PyTorch CPU FP32 ve tek iş parçacığı kullandı.

|B|MAC|RGB MAE|Doku hatası|A / B p50|A / B p99|
|---|---:|---:|---:|---:|---:|
|narrow|655.360|0,013951|0,003437|0,219 / 0,221|0,954 / 1,266|
|local|1.032.192|0,013959|0,003401|0,215 / 0,122|0,898 / 0,638|
|half|294.912|0,013842|0,006396|0,216 / 0,189|1,964 / 3,010|
|groups|884.736|0,025915|0,004903|0,230 / 0,248|1,199 / 1,792|
|reuse|1.179.648|0,011436|0,003325|0,227 / 0,239|2,387 / 2,004|
|fuse|1.179.648|0,011436|0,003325|0,219 / 0,226|1,008 / 1,614|

Geniş bağlamı kaldırma, üç eşte de ortanca süreyi azalttı. RGB hatası arttı. Ağı 32×32 işlemek de üç ortancayı düşürdü, fakat doku hatası yaklaşık 1,92 katına çıktı ve p99 kötüleşti. Daha az hesap yapan iki gruplu karışım en yüksek renk hatasını üretti. Bu gözlemler ağırlıkları sabit tutan budama deneyine aittir. Küçük bir ağı yeniden eğitmenin sonucunu göstermez.

Yerinde ReLU ve birleştirilmiş son toplama ayrı ayrı A1'in tüm sonuçlarını korudu. En büyük fark sıfırdır. İlk işlem iki kez 196.608 baytlık ReLU sonucu, ikincisi 49.152 baytlık çarpım sonucu için ayrı tensör gereksinimini kaldırır. Bu sayılar eşzamanlı tepe bellek kazancı anlamına gelmez. Yerinde ReLU'nun ortanca süresi üç eşte de uzadı. Birleştirilmiş işlemin üç eşteki farkları farklı işaretlidir. A1'in kendi p99 değerleri de değişkendir. CPU maliyet kazancı belirsizdir. Donanım ve oyun performansı bu deneyde ölçülmedi. Model seçimi değişmedi.
