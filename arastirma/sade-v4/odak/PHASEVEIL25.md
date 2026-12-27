# Bağımsız sınav · Witness 3,00

**V3 kullanımda kalıyor.** Tek aday [önceden sabitlenen Witness](PHASEVEIL25-PLAN.md). 12 koşulda da iz azaldı. Dördünde dalgalanma arttı. V3'ün sabit kaldığı adımlarda 6.098 yeni renk sıçraması ölçüldü. Sonuç başarısız.

[İkili listesi](evidence/phaseveil25_methods.json) · [Çalıştırma kaydı](evidence/phaseveil25_capture.json) · [Piksel, alan, kare ve alt gruplar](evidence/phaseveil25_score.json) · [Tekrar denetimi](test_veilresult25.py) · [Ölçüm tanımları](PHASEVEILSCORE.md)

## Ne sınandı?

İki hareketli örtücü, üç ayrı sabit zemin, zıt hareket veya farklı zamanlarda frenleme. 384×216 RGB8, iki vekil ağ, yöntem başına 144 kare ve ağ başına 7 yöntem. Toplam 2.016 yazılımsal Vulkan karesi. Ağ ve yöntem başına 39.066 merkezde 234.396 açık yaş, 195.330 ardışık geçiş. Bütün eşlerde aynı adres sırası. C++ değerleri Python toplamlarıyla ve kaydedilmiş SHA-256 değerleriyle karşılaştırıldı. Puanlayıcı ikinci çalıştırmada aynı dosyayı üretti.

İz, dalgalanma ve renk sütunları V3'e göre yüzde değişim. Düşük daha iyi. Yeni sıçrama, V3'te R−G ve B−G değişiminin sıfır olduğu gözlemde adayın bu iki değerden en az birini bir koddan fazla değiştirmesidir. Aynı noktadaki farklı adımlar ayrı sayılır. Son sütun V3'e göre en kötü tam 5×5 renk hata enerjisi artışı, kod².

|Ağ|Zemin|Hareket|İz %|Dalga %|Renk %|Yeni sıçrama|5×5|
|---|---|---|---:|---:|---:|---:|---:|
|A|Basamak|Zıt|−86,49|−18,00|−53,77|48|+568|
|A|Basamak|Fren|−90,58|−38,54|−65,94|12|+35|
|A|İnce teller|Zıt|−69,92|+33,01|−45,09|216|+1357|
|A|İnce teller|Fren|−64,68|+70,50|−40,91|154|+801|
|A|Renkli çaprazlar|Zıt|−78,14|−18,42|−54,92|1033|+3261|
|A|Renkli çaprazlar|Fren|−73,70|−9,36|−49,43|518|+3694|
|B|Basamak|Zıt|−87,29|−27,00|−53,99|242|+205|
|B|Basamak|Fren|−90,17|−36,12|−62,83|92|+89|
|B|İnce teller|Zıt|−77,91|+14,85|−32,58|225|+1162|
|B|İnce teller|Fren|−73,32|+48,22|−31,00|129|+629|
|B|Renkli çaprazlar|Zıt|−77,43|−9,67|−47,55|2398|+2605|
|B|Renkli çaprazlar|Fren|−75,18|−3,90|−46,58|1031|+2262|

## En kötü hareket

İlk ağın teller önünde frenleme koşulunda 217.312 kod² hareket hatasının 213.654'ü ilk geçişte. Tel ve şeritlerin dışında kalan zeminde 181.405, tel üzerinde 21.324, şeritte 11.209, kesişimlerde 3.374. Aynı zeminde Bridge'in karşılığı 8.656, V3'ün 39.725. Açılma karesi tek olan merkezler 193.645 kod² üretti. Alt kümeler farklı bölümlendirmeler, birbirine eklenemez.

En büyük 5×5 geçiş kaybı (134,119) merkezli, kare 6. V3 ve Bridge sıfır, Relay ve Witness 10.045 kod². En kötü piksel (119,47) kare 4, V3 1, Witness 900 kod². Kare 2'de değerlendirilen 937 merkezde V3 7.614, Witness 57.217 kod². Bu dağılım, yüzeyin tek renk görünmesinin yakınındaki telden etkilenmiş bir ağ yanıtını dışlamadığını gösteriyor. Aynı ilk yanıtı denetlemek ikinci çağrıya giren çevrenin de temiz olduğunu doğrulamıyor.

Her iki ağ ve tüm sahneler birlikte, V3'ün RGB değerleri sabitken 5.039 yeni RGB adımı, renk farkları sabitken 6.098 yeni renk adımı var. Bunlar kesişebilir. Parlaklık aralığına dayalı taşma göstergesi 1.090 yeni örnek verdi, görsel olarak onaylanmış halo sayısı değildir. Olaysız eşlerde bu yeni RGB ve renk adımları sıfır. Variance ve Bridge 12 koşulda dalgalanmayı iyileştirse de 5.507 ve 6.955 yeni renk adımı üretti. Ayrıca [geliştirme](TRANSPORT.md) koşullarında dalgalanma kayıpları vardı. Başka yöntemin kazanımı Witness'a aktarılmadı.

## Karar ve yeniden sınama

Yeni adaylar için bu altı sahne artık geliştirme verisi. Daha sonra bağımsız sonuç elde etmek için yeni girdi gerekiyor. Bir sonraki deneyde grup sınırına göre değişmeyen komşu desteği ve ikinci çağrının çevresel tutarlılığı ayrı ayrı incelenmeli. Henüz gerçek hareketli NVIDIA karşılığı, giriş gecikmesi, mikro takılma, FPS veya fiziksel RX 9070 XT ölçümü yok.

```
python3 -B -m unittest test_veilresult25
python3 -B phaseveilscore.py "$RUN" 5306c3445f471cc3f07c7814fc8ea88169a1c2a98adabe3f8749537b452d41ba 3772b1f5bba677016db1c3478db1efeec131d30007630d6b45981a9ed7203952 --verify "$RUN/score.json"
```
