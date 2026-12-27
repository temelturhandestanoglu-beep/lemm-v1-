# Çift Eksen · 2,00 için bağımsız CPU adayı

[Ön kayıt ve formül](PLAN.md) · [İşlemci hesabı](cifteksen.py) · [Kayıt](cifteksen.json) · [Testler](test_cifteksen.py) · [Derlenmemiş GLSL taslağı](cifteksen.glsl)

**Merkezdeki tek hatalı geçmişi çevreden ayırabildi. Aynı hata çevreye yayıldığında güvendiği örnekler kaldı.** Yeni açılan yerlerde ve ilk ölçümü doğru, ikinci ölçümü yanlış olan örneklerde kazanım var. Ani ışık değişimi, eksik çevre ve gerçek faz farkının silinmesi nedeniyle bu sonuçlar kullanıma geçiş için yeterli değil.

## Gözlemler

[Rota ve Aralık'ın](../README.md) iki kare önce ölçülen eş fazı bugünküyle uyuştuğunda güveni tam kabul edebildiğini gördük. Yalnız diğer fazdaki hatayı bu bilgi açıklamıyor. [Tek ölçümden enerji eşlemeyle](../NORMPAIR.md) ortalama hedefe yaklaşılsa da gerçek yerel etkisini yitiren bölgeler arttı.

Çift Eksen, mevcut grupta merkeze ek olarak dört noktayı kullanır. Karşılıklı iki uç X girdi rengi, N taze artım ve faz farkı bakımından tutarlıysa eksen destek verir. Sağ–sol veya yukarı–aşağı tek başına yeterli olabilir. Eşit kuvvetle zıt yanıt veren iki eksen birbirinin desteğini kaldırır. H, diğer fazın bir kare önceki artımına güncel fazdaki iki karelik farkın yarısı eklenerek hesaplanır. Eksenler renk yerine H−N farkını aktarır. Ağın taze ölçümü F doğrudan kendi geçişine girer. Öngörülen ikinci artım geçmişe yazılmaz.

Merkez ağırlığı c ve dış destek w için **c ≤ (1+w)/2**. Çevre desteği yoksa merkez güveni en fazla 1/2. Dış destek tamken merkez faz farkı ile çevrenin kestirimi arasında en az dört kod fark varsa c=0. Sayısal olarak geçersiz veya ekran dışına çıkan merkez hareketinde c daima sıfır. Her iki kaynak kullanılmazsa ikinci artım da F olur. Bu durumda yanlış geçmişin etkisi kesilir, iki ayrı fazı yeniden kurma güvencesi kalmaz.

B=4+‖N‖∞ kod için faz sapması 2B sınırına ulaşırsa ilgili kaynağın ağırlığı sıfır olur. Tahmin ile F arasındaki en büyük kanal farkı en çok 2B+‖N−F‖∞ olur. Bu bir büyüklük sınırıdır. Doğru faza olan hatayı veya asgari etki enerjisini garanti etmez.

## Aynı sekiz koşul

Her satırda 512 merkez × 8 kare × iki ilk yuva × iki analitik yanıt ilişkisi kullanıldı. Sekiz girdi özeti ve önceki basit tutma, Rota ve Aralık kayıtlarının her alanı aynen doğrulandı. Bu sentetik banka önceden incelenmiştir. Her hücre **ortalama mutlak hata / hata değişiminin RMS değeri** verir. İki ölçü de RGB8 kodudur.

| Koşul | Rota | Aralık | Çift Eksen |
|---|---:|---:|---:|
| Sabit ve güvenli | 0 / 0 | 0 / 0 | 0 / 0 |
| Doğrusal değişim | 0,483 / 1,253 | 0,207 / 0,818 | 0,004 / 0,089 |
| Işık | 0,616 / 2,381 | 0,632 / 2,289 | 0,663 / 2,620 |
| Yeni açılma | 0,504 / 2,180 | 0,298 / 1,383 | 0,129 / 0,722 |
| Geçersiz hareket ve desteksiz çevre | 1,330 / 3,849 | 1,330 / 3,849 | 1,330 / 3,849 |
| İki faz da yanlış | 0,509 / 2,148 | 0,250 / 1,207 | 0,129 / 0,722 |
| Yalnız diğer faz yanlış | 3,266 / 3,337 | 3,266 / 3,337 | 0,129 / 0,722 |
| Taze ölçüm de hatalı | 1,999 / 5,867 | 1,811 / 5,561 | 1,703 / 5,364 |

* Doğrusal değişimde iki karelik farkın yarısı ilk derecede doğru kestirim verir. Tam destekli eksenler bu hesapta merkezi değiştirmiyor. Ani ışıkta aynı varsayım bozuluyor. Aralık'tan Çift Eksen'e geçince sabit hedefte bir kodu aşan adımlar 4.853'ten 4.937'ye, tepe hata 7'den 8'e çıktı.
* Yeni açılmada ilk kare hatası 0,784'ten 0,345'e, renk farkı RMS hatası 1,190'dan 0,632'ye, çizgi eğimi hatası 0,685'ten 0,591'e indi. Sabit hedefte 14.336 geçişte yeni RGB adımları 3.312'den 1.413'e indi. Etki RMS 8,190, hedef 8,182. İki fazın ve yalnız diğer fazın yanlış olduğu koşullarda da aynı sonucun çıkma nedeni ilk üç yaştaki 6.144 örnekte merkezi dışlayıp aynı çevreyi kullanması. Üç bağımsız başarı olarak sayılmamalı.
* Hatalı taze ölçümde ortalama hata düşse de tepe 15'ten 16 koda yükseldi. Yerel RGB etkisinin normu hedefin yarısının altında kalan merkezler Aralık'ta 144, Çift Eksen'de 171. Hedefe göre ters yönlü etki 300'den 264'e indi. Desteksiz ve geçersiz harekette üç yöntem de 12.782 / 14.336 yeni adım üretti.

## Yanlış güvenin sınırı

1. **Komşu yerleri belirleyici.** Bankada ince çizgiyi yatay uçlar izliyor. Aynı hesabı dört çapraz üzerinde yürütünce sabit çiftte hata 0'dan 0,342'ye, yeni açılmada 0,129'dan 0,712'ye çıktı. Eksenlerin yerini veya aynı eksendeki iki ucu değiştirmek sonucu değiştirmiyor. Yeni bir çizgi geometrisinde başarı varsayılmamalı.
2. **Yanlış geçmiş tüm eksenlere taşınabilir.** Yalnız diğer faz bozukken merkezdeki aynı ±9 kod hatayı dört uca da ekleyince ilk üç yaşta 4.494 / 6.144 merkez c>0,75 aldı. Hata 3,020 koda, sabit hedefte yeni adımlar 2.865'e çıktı. Hareket ve eş faz uyuşması tek başına bu riski kapatmıyor.
3. **Aynı gözlemler iki gerçeğe uyuyor.** Merkezdeki G farkını bu kez istenen gerçek faz kabul edip gözlemleri hiç değiştirmeyince Rota ve Aralık'ın hatası sıfır oldu. Çift Eksen'in hatası 3,265 kod oldu. 1.281 merkezde etki hedefin yarısından küçük kaldı. Yerel ortalama doğruluk meşru ayrıntının silinmesi riskini gizleyebilir.

Son iki kontrol kayıt içinde `extra` alanındadır. Bunlar tanısal karşı örneklerdir. Yeni kamera veya gerçek model başarısı bildirmez.

## Tekrar

```bash
cd /workspace/sade/arastirma/sade-v4/mochi/two/next
source /workspace/scratch/env.sh
ulimit -v 285000
taskset -c 0 nice -n 19 python3 -B -m unittest -v test_cifteksen
taskset -c 0 nice -n 19 python3 -B cifteksen.py --verify
```

On test ve ikinci tam hesap geçti. GLSL yalnız taslak. 2,00 için grup okuması yapıldığında `estimateTwo` yerine konabilecek işlevi gösterir. Taslağın kullandığı adresler merkez ile `g_place[5..8]`. Ek resim örnekleme, yazma veya bariyer çağrısı yok. Tam güvenli piksellerde de dört komşuyu inceler. Sekiz yerine dört adres kullanması tek başına daha düşük çalışma maliyetini kanıtlamaz. Derleme, model, Vulkan veya oyun sınaması yapılmadı.
