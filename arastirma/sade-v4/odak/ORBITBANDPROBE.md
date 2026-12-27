# Sınırlı dönüşün bir kodluk adımlara etkisi

**Dört çözüm de 589.824 adımda ham renk sınırını korudu.** Eğitim koşullarını geçen ve dönüş kullanan tek çözüm low. Bu çözüm guard.turn ile karşılaştırıldığında Q ve ters hareketin saklanmış renk aşımını düşürdü. P hareketinde sayı 518'den 1.707'ye yükseldi. P'de tek RGB kanalı bir kodu aşan olay sayısı da 0'dan 59'a çıktı.

[Ön kayıt](ORBITBAND-PLAN.md) · [Ağırlık kaydı](evidence/orbitband.json) · [Ölçüm](orbitbandprobe.py) · [Altı test](test_orbitbandprobe.py) · [Aşım ve tepe kayıtları](evidence/orbitbandprobe.json) · [Önceki kontrol](GUARDPROBE.md)

## Ham sınırın denetimi

686189c ile sabitlenen her denemenin son yuvarlanmış ağırlıkları kullanıldı. Eğitim başarısı ile ham renk sınırının sonucu ayrı kaydedildi. free ve high, 105 eğitim koşulunun ikisini ihlal etti. free, sıfır dönüşe ulaştı. zero ve free, farklı eniyileme kısıtları nedeniyle ayrı satırlar.

Sabit X ile bir kanalda P ±1, Q ±1 veya P ve Q zıt yönde birer kod değiştirildi. 32.768 merkez, üç kanal ve iki işaret her yönde 196.608 adım veriyor. Bu ilk tabloda **V3 ile hiçbir altküme seçilmedi**. Sayılar |Δ(R−G)| ve |Δ(B−G)| içinden büyük olanın tüm adımlardaki tepesidir. Her sütunda ölçülen tepe ve katsayılardan hesaplanan üst sınır var.

| Model | γ | Eğitim ihlali | P tepe / sınır | Q tepe / sınır | Ters tepe / sınır |
|---|---:|---:|---:|---:|---:|
| zero | 0,0 | 0 | 0,503296 / 0,503296 | 1,000000 / 1,000000 | 1,000000 / 1,000000 |
| free | 0,0 | 2 | 0,504150 / 0,504150 | 0,999512 / 0,999512 | 0,999512 / 0,999512 |
| low | 0,03125 | 0 | 0,564372 / 0,586522 | 0,998854 / 0,999516 | 0,989718 / 0,999558 |
| high | 0,0625 | 2 | 0,633750 / 0,678050 | 0,998197 / 0,999521 | 0,979802 / 0,999483 |

Ham renk iki yoldan doğrulandı. Ortak parlaklıklı çıkışın kanal farkları, F ve K için önceki parçalı eğri yordamı ve yansıma teriminden ayrıca kurulan farklarla karşılaştırıldı. Her hareket için önce kanal farkını alıp ardından adımı ölçmekle, önce adımı alıp ardından kanal farkını ölçmek aynı aşım kümesini verdi. `valid` katsayı denetimi, yön başına `1−margins` sınırı ve bir kod eşiği ayrı ayrı sınandı. Sayısal tolerans önceki bankadaki 10⁻¹⁰ kod. zero tepesinin bir kodu 1,14 × 10⁻¹³ kadar aşması bu tolerans içinde. low için çözüm sırasında ayrılan 4/8192 payın yuvarlama sonrasında Q yönünde yaklaşık 0,000484, ters yönde 0,000442 kadarı kaldı.

## Aynı koşullarda dört aşama

Renk sütununda V3 saklama sonrasında iki kanal farkını da sabit tuttuğunda R−G veya B−G adımının bir kodu aşması sayıldı. RGB sütununda V3'ün üç kanalı birden sabit tuttuğu altkümede herhangi bir kanalın bir kodu aşması sayıldı. P, Q ve ters hareket için renk paydaları sırasıyla 162.196, 2.424 ve 2.695. RGB paydaları 162.170, 2.302 ve 2.424. V3 ayrı hesaplandı ve hiçbir gösterim girdisine eklenmedi.

Sütun içindeki sayılar sırayla **ham / kutu / FP16 / RGB8**. Her aşamada aynı girdi çiftleri yeniden sayılıyor. Olive ve guard.turn kayıtları önceki sayılarla, tepe konumlarıyla ve hareketlerle birebir eşleşti.

| Giriş | Model | Renk aşımı | RGB aşımı |
|---|---|---:|---:|
| P | olive | 0 / 0 / 0 / 377 | 0 / 0 / 0 / 0 |
| P | guard.turn | 0 / 0 / 0 / 518 | 5 / 4 / 1 / 0 |
| P | zero | 0 / 0 / 0 / 1165 | 566 / 363 / 329 / 35 |
| P | free | 0 / 0 / 0 / 1166 | 569 / 365 / 333 / 39 |
| P | low | 0 / 0 / 0 / 1707 | 848 / 477 / 428 / 59 |
| P | high | 0 / 0 / 0 / 2430 | 1134 / 601 / 520 / 84 |
| Q | olive | 0 / 2 / 791 / 211 | 1071 / 753 / 826 / 238 |
| Q | guard.turn | 1409 / 1409 / 1290 / 327 | 1393 / 1315 / 1208 / 310 |
| Q | zero | 0 / 10 / 601 / 203 | 1299 / 846 / 892 / 224 |
| Q | free | 0 / 10 / 561 / 199 | 1298 / 843 / 887 / 220 |
| Q | low | 0 / 11 / 146 / 192 | 1220 / 784 / 743 / 217 |
| Q | high | 0 / 20 / 58 / 152 | 1122 / 714 / 669 / 215 |
| Ters | olive | 0 / 1 / 8 / 201 | 922 / 654 / 640 / 258 |
| Ters | guard.turn | 778 / 779 / 717 / 361 | 1078 / 918 / 871 / 373 |
| Ters | zero | 0 / 7 / 127 / 209 | 1097 / 691 / 703 / 328 |
| Ters | free | 0 / 7 / 110 / 203 | 1096 / 691 / 696 / 327 |
| Ters | low | 0 / 10 / 13 / 159 | 1021 / 621 / 627 / 292 |
| Ters | high | 0 / 17 / 18 / 114 | 944 / 568 / 565 / 281 |

## Hangi aşamalar sorunlu kaldı?

P yönünde low için FP16'ya kadar renk aşımı sıfır. RGB8 aşamasındaki 1.707 olayın 1.697'sinde tek bir RGB kanalı bir kodu aşmadı. Bir kanal yukarı, bir başkası aşağı yuvarlandığında renk farkı iki kod oynayabiliyor. Q ve ters yönde kutu işleminden hemen sonra sırasıyla 11 ve 10 renk aşımı görüldü. Ham fark sınırı ortak parlaklığın tek kanaldaki hareketine veya kutu ve yuvarlamadan sonraki adıma garanti vermiyor.

Her bir adımın guard.turn ve low işaretlerini eşleyince son saklama aşamasındaki değişim aşağıdaki gibi. Eklenen ve giderilen sayılar aynı seçili altkümede ölçüldü.

| Giriş | Renk eklenen / giderilen | RGB eklenen / giderilen |
|---|---:|---:|
| P | 1689 / 500 | 59 / 0 |
| Q | 147 / 282 | 124 / 217 |
| Ters | 120 / 322 | 133 / 214 |

Kayıtta `rows` altında tüm altkümeler, `vs_guard` altında aynı hareketlerdeki ekleme ve giderme sayıları, `peak` altında merkez indeksi ile çeyrek kod cinsinden hareket var. guard.turn satırındaki `vs_turn` önceki turn/0.25 karşılaştırmasını aynen korur. Bu önceden kullanılmış geliştirme bankasıyla yalnız tam güvenli merkez ve 3,00 güç ölçüldü. Sonuçlar sahne, zamansal davranış veya cihaz performansı hakkında genellenemez.

## Tekrar

İlk komut tüm adımları yeniden üretip kayıtla birebir karşılaştırır. İkincisi birim testlerini çalıştırır. Kayıt ilk kez `--rerun` ile oluşturuldu.

```sh
taskset -c 1 python3 -B orbitbandprobe.py --check
taskset -c 1 python3 -B test_orbitbandprobe.py
```
