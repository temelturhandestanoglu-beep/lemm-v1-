# 2.1.16 · Karma sahnelerde bölgesel renk deneyi

19 Aralık 2026. Canlı oyunda kullanıma alınmadı. Moddaki [ortak RGB kaydırması](renk-ayrinti.md) yeni kurulumda kapalı kalıyor. Aşağıdaki araştırma kodu kurulum dosyalarına girmiyor ve oyun sırasında kaynak tüketmiyor.

## Hangi ayrıntı korunuyor?

Her komşu pikselin işaretli RGB farkını aynen korumak, iki piksele aynı miktarı eklemeyi gerektirir. Bu koşul görüntünün her yerine uygulanınca tek bir ortak düzeltme kalır. Bölgeler arasında farklı miktarları ancak bazı sınırların değişmesine izin vererek uygulayabiliriz.

[CPU deneyi](../../arastirma/renk/seviye-esleme/regional216.py) tüm pikselleri ve sekiz komşuyu denetler. Bir adım RGB8'de en çok 1, RGB10'da en çok 4 koddur. R, G, B, üç kanal farkı ve Rec.709 kod parlaklığında hata büyüyemez. 8 bitte 12, 10 bitte 48 koddan küçük basamaklar korunur. Daha güçlü bir kenar yalnızca aynı yönde ve oyundaki karşılığına kadar büyüyebilir. İkinci farkın işareti korunur ve büyüklüğü küçülemez. Düz bölgede yeni çizgiye izin verilmez.

Aynı düzeltme yönünü paylaşan noktalar birlikte değerlendirilir. Piksel başına OKLab açıklık ve renk hatası ile komşuların açıklık ve renk farkı ayrıca denetlenir. Reddedilen bir yön çıkınca sonuç yeniden kontrol edilir. Bu ölçüler bütün algısal değişiklikleri kapsamaz.

## Hangi sonuç kararı değiştirdi?

- Meşale sahnesinde piksel başına renk hatası azalırken NR'nin eklediği tek kodluk saç çizgilerinin 4.538 komşu çiftinin tamamında açıklık kontrastı azaldı. En büyük göreli düşüş 8 bitte %0,120900, 10 bitte %0,120916. Görünürlüğü ölçülmedi. Komşu denetimini ekleyince sahne ham NR ile aynı kaldı.
- 256×256 iki renkli testte yalnız oyun referansının köşesindeki tek bir piksel doğru renge döndü. NR sabitti. Düz alanda çizgi açmamak için o yarının düzeltmesi kalkınca **değişmeyen 32.767 piksel** de bir anda değişti. Açılıp kapanmayı kilitlemek tekrarı engelledi, ilk değişimi önleyemedi. Aynı üç kareyi önceden tarayarak bu sayı sıfıra indi. Canlı bir oyunda sonraki kareler hazır değildir.
- Önceden kayıtlı bir sahnede ön tarama tek bir sabit izin kümesi belirler. Bu yöntem oyunda bekleme, tampon veya kare sırası değişikliği gerektirmemesi için yalnız çevrimdışı araştırmada tutuldu.

## Sonuçlar

Gerçek ekran kartı veya oyun kaydı kullanılmadı. Rakamlar yapay oyun ve NR çiftlerinde işlemci sonuçlarıdır. Her iki bit derinliğinde on desen, 161×93'te 64, 643×367'de 4, 3840×2160'ta 1 hareket evresi kullanıldı. 1.380 karede 203.931.920 piksel incelendi. 138 karede bir değişiklik oldu. Bunların hepsi aynı kontrollü kabartma deseni ailesinden. Diğer dokuz desende düzeltme yapılmadı. Bunların içinde NR'nin doğru olduğu bir kontrol de var. Bunu oyunlardaki başarı yüzdesi olarak yorumlamayın.

| 4K kabartma deseni | Ortalama mutlak kanal hatası | Değişen piksel sayısı |
|---|---:|---:|
| 8 bit | 5,862147 → 5,429011 | 3.592.607 |
| 10 bit | 23,188672 → 21,456126 | 3.592.607 |

[Bağımsız tam sayı denetimi](../../arastirma/renk/seviye-esleme/regional_check216.py) ve ayrı çift duyarlıklı OKLab denetimi kullanıldı. Ayrıca 2.560 küçük rastgele vaka, iki ayrı 96 karelik tek piksel testi ve kasıtlı bozuk kenarlar denendi. Canlı kullanıma engel olan tek piksel deneyi, sorunun gözden kaçmaması için olumsuz kontrol olarak saklandı.

## Tekrar çalıştırma

Depo kökünde Python ve NumPy ile çalışır. Son komut, modun aynı kare için yazdığı oyun.bmp, nr.bmp ve sonuc.bmp dosyalarını okur. Çıktıları değiştirmez.

```sh
cd arastirma/renk/seviye-esleme
python -I -B regional_check216.py
python -I -B regional_stress216.py
python -I -B regional_eval216.py --full
python -I -B regional_eval216.py --capture KARE_KLASORU
```
