# Sabit kask, hareketli zemin ve renk tutarlılığı

[Ek test betikleri ve çıkarma komutu](YONTEM.md)

Bu çalışma 192×112 SDR görüntüde ekrana sabitlenen bir kaskı ve kayan dokulu bir duvarı inceler. Kaskın girdi rengi ve biçimi hiç değişmez. Duvar sağa ve sola kare başına 1,5, 4 ve 11 piksel kayar. Her 16 karelik klibin ilk iki karesi ve görüntünün en dışındaki 12 piksel değerlendirme dışıdır. Durağan bir kontrol klibi ayrıca ölçülür. Derinlik verilmez. Kaskta sıfır, duvarda gerçek kaymanın ters yönündeki hareket vektörü kullanılır.

Her sürümün RenoDX aşaması kendi çekirdeği ve gölgelendiricisiyle çalışır. Gerçek 2 ve Gerçek 3 çıktıları ayrı karşılaştırılır. Aynı girdi, aynı filtre ve aynı geçiş sayısı için dört sürümde de Gerçek çıktılar bayt düzeyinde eşittir. Tablolar, iki sentetik filtrenin mutlak hata ortalamalarına eşit ağırlık verir. Tüm değerler 0–255 ölçeğindedir.

Fark her pikselde ve kanalda Hızlı çıktısından ilgili referansı çıkararak hesaplanır. Renk bileşeni için üç kanal çiftinin hataları arasındaki mutlak farkın ortalaması alınır. Bu sayede bütün kanalları aynı miktarda değiştiren bir parlaklık farkı renk kayması olarak sayılmaz. Bu değer algısal renk uzaklığı ölçüsü değildir.

Titreşim, işaretli hatanın aynı yüzeyde bir önceki kareye göre ortalama mutlak değişimidir. Hareket eden dokunun kendisi bu ölçüme doğrudan girmez. Yarım piksellerde doğrusal ara değerleme uygulanır. İki kare aralığında tüm yer değiştirmeler tam pikseldir. Görünürlüğün kesildiği noktalar ve farklı yüzeylere taşan örnekler karşılaştırılmaz. Yeni açılan şeridin önceki karede karşılığı olmadığı için titreşim sütunu boştur.

Kenarlar siluetin iki yanındaki altışar piksellik bölgelerdir. İzlenen duvar, bu kuşağın dışındaki ve önceki iki karede de görülen bölgedir. Yeni açılan şerit, önceki karede kask arkasında kalan duvarı gösterir. Sonraki üç karedeki şerit ayrıca ölçülür. Bu son iki bölge, kenar bölgeleriyle kısmen örtüşebilir ve toplama dâhil edilmemelidir.

## Hızlı 2.1.17 ile fark

| Bölge | Güç | Eski 2.2 | 2.2.1 | Yeni 2.2 | Yeni 2.2 renk bileşeni | Yeni 2.2 p99 | Yeni 2.2 tepe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Kask içi | 2 | 0,0821 | 0,3672 | 0,0744 | 0,1209 | 1 | 3 |
| Kask içi | 3 | 0,0890 | 0,4556 | 0,0854 | 0,1349 | 1 | 4 |
| Kask kenarı | 2 | 0,6175 | 0,7406 | 0,3636 | 0,4768 | 3 | 5 |
| Kask kenarı | 3 | 0,7603 | 0,8626 | 0,4250 | 0,5606 | 3 | 7 |
| Duvar kenarı | 2 | 0,6737 | 0,7993 | 0,5793 | 0,6260 | 6 | 13 |
| Duvar kenarı | 3 | 1,0432 | 1,2217 | 1,0273 | 1,0623 | 9 | 16 |
| İzlenen duvar | 2 | 0,0481 | 0,2982 | 0,0403 | 0,0664 | 1 | 4 |
| İzlenen duvar | 3 | 0,0552 | 0,3595 | 0,0485 | 0,0768 | 1 | 5 |
| Yeni açılan şerit | 2 | 1,1573 | 0,9782 | 1,0286 | 0,9501 | 7 | 13 |
| Yeni açılan şerit | 3 | 2,7219 | 2,6348 | 1,8186 | 1,7720 | 10 | 16 |
| Sonraki üç kare | 2 | 0,3606 | 0,5342 | 0,3855 | 0,4505 | 5 | 13 |
| Sonraki üç kare | 3 | 0,4224 | 0,6322 | 0,7955 | 0,8393 | 7 | 16 |

İlk sürüm sütunları ortalama mutlak farkı, p99 sütunu iki filtrenin ayrı ayrı hesaplanan yüzde 99 sınırlarının büyüğünü verir.

## Hızlı 2.1.17 farkının zamanla değişimi

| Bölge | Güç | Eski 2.2 | 2.2.1 | Yeni 2.2 | Yeni 2.2 iki kare | Yeni 2.2 en büyük kanal sapması |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Kask içi | 2 | 0,0385 | 0,0646 | 0,0382 | 0,0624 | 0,0590 |
| Kask içi | 3 | 0,0360 | 0,0738 | 0,0384 | 0,0641 | 0,0797 |
| Kask kenarı | 2 | 0,4570 | 0,3938 | 0,2083 | 0,2941 | 0,5357 |
| Kask kenarı | 3 | 0,5295 | 0,4522 | 0,2172 | 0,3141 | 0,6357 |
| Duvar kenarı | 2 | 0,5763 | 0,7272 | 0,4655 | 0,4310 | 0,4179 |
| Duvar kenarı | 3 | 0,7343 | 0,9107 | 0,6797 | 0,6643 | 1,1654 |
| İzlenen duvar | 2 | 0,0521 | 0,1899 | 0,0528 | 0,0723 | 0,0243 |
| İzlenen duvar | 3 | 0,0585 | 0,2238 | 0,0811 | 0,1144 | 0,0329 |
| Yeni açılan şerit | 2 | — | — | — | — | 1,3513 |
| Yeni açılan şerit | 3 | — | — | — | — | 2,9840 |
| Sonraki üç kare | 2 | 0,6179 | 0,6715 | 0,5617 | 0,8252 | 0,3864 |
| Sonraki üç kare | 3 | 1,1690 | 1,2856 | 1,1465 | 1,6414 | 1,0875 |

İlk sürüm sütunları tek kare aralıklı titreşim ölçümüdür. Son sütun, iki filtre ve üç renk kanalı arasında mutlak değeri en büyük işaretli ortalama sapmayı büyüklük olarak gösterir.

## Aynı güçteki Gerçek geçiş ile fark

| Bölge | Güç | 2.1.17 | Eski 2.2 | 2.2.1 | Yeni 2.2 | Yeni 2.2 renk bileşeni | Yeni 2.2 p99 | Yeni 2.2 tepe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Kask içi | 2 | 0,3653 | 0,3456 | 0,2200 | 0,3456 | 0,6139 | 1 | 1 |
| Kask içi | 3 | 4,9337 | 4,9400 | 4,9450 | 4,9368 | 4,0690 | 16 | 17 |
| Kask kenarı | 2 | 0,6080 | 0,5733 | 0,3878 | 0,4668 | 0,6153 | 4 | 10 |
| Kask kenarı | 3 | 6,0824 | 6,3612 | 5,9362 | 6,0374 | 3,4617 | 17 | 24 |
| Duvar kenarı | 2 | 0,7983 | 0,6590 | 0,1948 | 0,7590 | 0,9737 | 6 | 10 |
| Duvar kenarı | 3 | 4,9039 | 4,5761 | 4,2766 | 5,4490 | 6,3671 | 20 | 28 |
| İzlenen duvar | 2 | 0,3234 | 0,3146 | 0,1239 | 0,3165 | 0,5296 | 1 | 5 |
| İzlenen duvar | 3 | 3,9941 | 4,0008 | 4,0114 | 3,9970 | 4,7079 | 9 | 11 |
| Yeni açılan şerit | 2 | 0,9842 | 0,8290 | 0,2003 | 0,9395 | 1,2151 | 5 | 9 |
| Yeni açılan şerit | 3 | 6,8409 | 5,0004 | 4,5399 | 7,9416 | 9,8290 | 22 | 28 |
| Sonraki üç kare | 2 | 0,5692 | 0,3929 | 0,1425 | 0,5258 | 0,7391 | 4 | 10 |
| Sonraki üç kare | 3 | 3,9104 | 4,0205 | 4,0098 | 4,4728 | 5,1678 | 13 | 23 |

İlk sürüm sütunları ortalama mutlak farkı, p99 sütunu iki filtrenin ayrı ayrı hesaplanan yüzde 99 sınırlarının büyüğünü verir.

## Gerçek geçiş farkının zamanla değişimi

| Bölge | Güç | 2.1.17 | Eski 2.2 | 2.2.1 | Yeni 2.2 | Yeni 2.2 iki kare | Yeni 2.2 en büyük kanal sapması |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Kask içi | 2 | 0,0279 | 0,0118 | 0,0381 | 0,0139 | 0,0219 | 0,1464 |
| Kask içi | 3 | 0,0338 | 0,0026 | 0,0421 | 0,0083 | 0,0131 | 9,0889 |
| Kask kenarı | 2 | 0,3657 | 0,3925 | 0,1454 | 0,3042 | 0,4038 | 0,2410 |
| Kask kenarı | 3 | 0,5351 | 0,5330 | 0,2989 | 0,4499 | 0,6363 | 3,5794 |
| Duvar kenarı | 2 | 0,7272 | 0,6777 | 0,2018 | 0,7596 | 0,6435 | 0,3964 |
| Duvar kenarı | 3 | 1,4433 | 1,2676 | 0,7940 | 1,6033 | 1,5635 | 8,3148 |
| İzlenen duvar | 2 | 0,1691 | 0,1551 | 0,0938 | 0,1676 | 0,0661 | 0,1083 |
| İzlenen duvar | 3 | 0,2331 | 0,2118 | 0,1792 | 0,2453 | 0,1573 | 6,6456 |
| Yeni açılan şerit | 2 | — | — | — | — | — | 1,2277 |
| Yeni açılan şerit | 3 | — | — | — | — | — | 12,9142 |
| Sonraki üç kare | 2 | 0,6400 | 0,4381 | 0,1266 | 0,6426 | 0,8673 | 0,2038 |
| Sonraki üç kare | 3 | 1,5031 | 0,7576 | 0,4283 | 1,6454 | 2,8963 | 7,2344 |

İlk sürüm sütunları tek kare aralıklı titreşim ölçümüdür. Son sütun, iki filtre ve üç renk kanalı arasında mutlak değeri en büyük işaretli ortalama sapmayı büyüklük olarak gösterir.

## Sınırlar

Bu deney sabit bir kask ve sentetik bir duvar içindir. Eğitilmiş NR modeli, gerçek oyun karesi, oyuncunun monitörü, kare üretimi ve yükseltici kullanılmadı. Ayrıntılar aşağıdaki komutla temporal.json dosyasına yazılır.

## Tekrar çalıştırma

[Kaynak ve derleme dizinlerini](README.md) hazırlayın. Geçici verileri çalışma dizininin dışında tutun.

```bash
python3 -B fast_temporal.py --fixture v221 --ref217 v217 v217/spv --ref22 v22 v22/spv --ref221 v221 v221/spv --candidate aday aday/spv > temporal.json
python3 -B readout.py
```
