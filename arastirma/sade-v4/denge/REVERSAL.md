# Altı karede kalan iz ile düzensiz değişim

İşaretli hata her pikselin her kanalında, nesnenin veya ışığın bulunduğu eski geçmişten gelen görüntü eksi kontrol görüntüsü olarak tanımlanır. İki koşulda altı kare boyunca o pikselin girişi aynıdır. Ölçüm sıfırdan uzaklaşmayı ve geri dönüşü ayrı sayar. 1 kodluk farkların tamamı da hesaba katılır. Algıda görünürlüğün karşılığı doğrudan ölçülmez.

İlk karede 6 kodluk fark bırakıp hemen sıfıra inen dizi, önceki zamansal RMS ölçüsünde 2,68 verir. Yeni away değeri 0 olur. 2, 1, 0, 1, 0, 1 dizisinin RMS değeri sadece 1 ama away değeri 0,4'tür. İkinci dizide hata sıfırdan iki kez geri gelir. Bu örnekler tek kanallıdır. RMS ve kalan fark ayrıca tutulur. Sürekli 6 düzeyinde kalan hata da away için sıfırdır.

## Okuma

RROW satırları sırasıyla yüzey, olay, yöntem adı ve 20 sayısal değer içerir.

- paths, aynı altı kareyi tamamlayan piksel sayısının üç katıdır. first ve last mutlak kanal farklarının ortalamasıdır.
- fade ve grow adım başına mutlak hatanın azalışını ve artışını ayrı pozitif ortalamalar olarak gösterir. cross ardışık iki işaret farklıysa iki hatanın küçük mutlak değerini, diğer durumlarda sıfırı kullanır.
- away = grow + cross. İki ardışık hata p ve q ise o adım için (|q−p| + |q| − |p|)/2 kullanılır. Beş adımda ortalama alınır. Bir artış veya sıfırın ötesine geçen düzeltme ölçüyü artırır. tv = fade + grow + 2 × cross, adım başına toplam mutlak değişimdir.
- back, her dizideki toplam mutlak değişimin ilk ve son değer arasındaki mutlak farkı aşan kısmının yarısıdır. Diğer ölçüler gibi beş adıma ve tüm kanallara bölünür. Aralıksız tek yönde sıfırdan geçen bir dizi back için sıfır, away için pozitif değer verebilir.
- monotone hiç büyümeyen ve sıfırın karşı tarafına geçmeyen yolların oranıdır. Sıfırdan hiç ayrılmayan veya olduğu gibi kalan yollar dahildir. turned ardışık sıfır olmayan değişimlerin yön değiştirdiği, flipped ise sıfır değerleri atlayarak hatanın işaret değiştirdiği yolları sayar.
- reborn başlangıçta ya da daha sonra görülen farkın sıfıra inip tekrar belirdiği yolların oranıdır. late ilk karede hiç fark yokken sonradan fark çıkanların oranıdır. reborn2 iki kodu aşan farkın iki koda veya altına inip tekrar iki kodu aşmasıdır. Her oran 0–1 aralığındadır. Oranlar kesişebilir. Her yol her orana en fazla bir defa katılır.
- away2 ile away6 ilgili kareye geçişte ölçülen away değerleridir. Beşinin ortalaması away verir.

## Tekrar

isik/after.cpp içindeki anonim ad alanında assess tanımından önce reversal.inc dosyasını dahil et. assess içinde Measure r tanımının hemen altına assessReversal(mask,name,a,b), selfCheck girişine checkReversal() çağrısını ekle. SADE_LIGHT_AGES açıkken günlükte denge değişikliğiyle 110 RROW, 110 AROW ve 110 AAGE oluşur. Her satırın ilk sözcüğü tür olmalıdır. Dosya başına ayrı ve grup içi eşit ağırlıklı ortalama kontrolü için python3 -B check_reversal.py log1.txt log2.txt çalıştırılabilir.

Bağımsız matematik kontrolü için g++ -std=c++20 -O2 exhaustive.cpp -o exhaustive ve ardından ./exhaustive kullanılır. Altı kare için −4 ile +4 arasındaki dokuz kodun tüm 531.441 birleşimi kontrol edilir. İşaret ters çevirme ve zaman ters çevirme de sınanır. Bu test GPU çalıştırmaz.
