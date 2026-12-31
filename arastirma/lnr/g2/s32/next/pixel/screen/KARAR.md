# Yerel karar katkısı

Yöntem `decisions.py` ile her karede yerel karar kapısı ve aynı ağda bu kapının kanal bazında tek kare ortalamasına sabitlendiği müdahaleyi karşılaştırır. Ana gövde, uzmanlar, serbest düzeltme ve giriş değişmez. Pozitif sayı, aynı X üzerinde sabit kapının hatasından doğal yerel kapının hatası çıkarılınca elde edilen kazançtır. Müdahalenin iki ucu da CPU üzerinde sRGB8'e yuvarlanarak puanlanır. Bu sayede bir koda kadar izin verilen canlı shader farkı karşılaştırmaya girmez. Her koşul üç açık bölümde üçer kareden oluşur. Kareler bağımsız aile sayılmaz. Hiçbir sonuç kilitli kabul için yeterli değildir.

| Öğrenci | Tek lamba T kazancı | Kazanan | Tek lamba L kazancı | Normal Taa kazancı | Kazanan |
|---|---:|---:|---:|---:|---:|
| P01 | +0,00178057 | 9 / 9 | +0,00091119 | +0,00028729 | 8 / 9 |
| P06 | −0,00016916 | 0 / 9 | −0,00037849 | −0,00038673 | 0 / 9 |
| P07m | +0,00008003 | 9 / 9 | −0,00001870 | −0,00003355 | 0 / 9 |
| P12 | −0,00043203 | 0 / 9 | −0,00087955 | −0,00092965 | 0 / 9 |
| P13n | −0,00175584 | 1 / 9 | −0,00139050 | +0,00041539 | 8 / 9 |
| P17 | +0,00123992 | 9 / 9 | +0,00051762 | +0,00039604 | 9 / 9 |

P01 ve P17'de yerel kararın aynı ağ içinde faydası var. P07m tek lamba T hedefinde 9 karenin tümünde kazandı ama ortalama kazanım 0,0001'i aşmadı ve iki lambada yön tersine döndü. P06 ve P12'de sabit ortalama daha iyi çalıştı. P13n'nin normal oyunda ortalamaya göre kazanımı X'e karşı büyük kaybı gidermedi.

## Son üç açık oyun çalışması

Her satırdaki X ve eski ağlar o oturumun birebir aynı karelerinden gelir. Son dört fark sütunu canlı çıktının tam kare doğrusal RGB mutlak hatasından ilgili referans hatasının çıkarılmasıyla bulunur. Pozitif fark gerilemedir.

| Öğrenci | T için X | T için R42 | T için R52 | T için Y | T−X | L−X | Taa−X | Taa−F |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| P12 | 0,02337816 | 0,02255171 | 0,02287296 | 0,02319657 | −0,00018159 | +0,00406946 | +0,00451484 | +0,00476851 |
| P13n | 0,02331921 | 0,02226509 | 0,02226509 | 0,03682951 | +0,01351030 | +0,01906003 | +0,01732345 | +0,01754628 |
| P17 | 0,02276471 | 0,02167232 | 0,02177151 | 0,02345758 | +0,00069287 | +0,00575373 | +0,00575681 | +0,00580874 |

Her denemede 18 geçerli eşleşme ve en çok bir kod CPU farkı vardı. Görünür merkez alt sınırı P12 için 8872, P13n için 11031 ve P17 için 11632 pikseldi. Sabit kapıya geçince son RGB8'de değişen alan sırasıyla %59,06, %94,24 ve %82,75 oldu.

P13n'de nötr bölge hatası 0,003437'den 0,033725'e çıktı. P17'nin ışık iç bölge hatası 0,028774'ten 0,027079'a düştü. Nötr bölgede ise 0,003241'den 0,006701'e çıktı. P17 tek lambada sabit kapıya göre piksellerin %70,53'ünde daha iyi, %12,35'inde daha kötü sonuç verdi. Normal oyunda yararlı oran %34,88, zararlı oran %46,12. Normal oyunda daha az sayıda, daha büyük kazançlar yüzünden ortalama kazanç pozitif kalabildi. Her üç öğrenci de ayrı L ve Taa sınırlarında başarısız oldu.

## Denetim

`KULLANIM.md` içinde belirtilen ortamda aşağıdaki komutlar geçerlidir. Geçici çıktı yolu boş olmalıdır. İlk iki komut yalnız sayısal arşivleri inceler. Son komut gerçek oyunu yalıtılmış bir süreçte yeniden başlatır.

```sh
"$PY" -B -m unittest screen.test_decisions
"$PY" -B -m screen.decisions "$K/p17.json.gz"
"$PY" -B -m screen.paired s32/next/pixel/models/p17.lnr p17 "$D/tekrar17.json.gz"
```

Aynı komutlarda p17 yerine p12 veya p13n kullanılabilir. Sayısal kayıtlar, SHA doğrulaması, olumsuz örnekler, yerel gösterim ve ek rotalar için toplam 12 sınama geçti.
