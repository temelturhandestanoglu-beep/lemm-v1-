# P hareketi için ceza terimi, faz 0

**Sonuç.** `broad`, eski tanı bankasındaki 196.608 P adımının tamamında en büyük mutlak RGB değişimini hamda 0,84025 ve FP16 sonrasında 0,87158 kod olarak ölçtü. Saklanan RGB8'de bir kodu aşan RGB adımı kalmadı. Bunun iki önemli sınırı var. Seçim için kullanılan ayrı sentetik dizide 1,16661 kodluk bir örnek var. Eski bankada da Q ve ters yönlü hareketlerde Signed'a göre daha çok RGB aşımı, P hareketinde daha çok saklanmış renk aşımı görülüyor. Bu sonuç yalnızca geçmişsiz 3,00 merkez hesabını kapsıyor.

## Veri, model ve seçim

Eğitim görüntüleri için `calibration.read` ve `gladefit.data` kullanıldı. Üç stilin her birinde `(2i+j) mod 4 = 0` sağlayan 32 adet 108 × 108 merkez bölgesi, toplam 1.119.744 piksel var. Diğer fazlar kullanılmadı. Görüntüler, yeni yapay örnekler ve eski tanı bankasının rolleri ayrı tutuldu. V3, eğitim eşiklerini ve tanıdaki sabitlik maskelerini sağlıyor. Modelin girdileri yalnız X, P, Q.

Katsayılar `evidence/branchfit.json` içindeki `trials.broad[-1].weights` dizisinde. İlk 16 katsayı `groveplan.ACTIVE` sırasıyla ortak parlaklığa uygulanır. Sonraki altı terim de ortak parlaklığa eklenir. 0–1 ölçeğinde a=P−X, b=Q−P, t=b−a, h=‖t‖²/(‖t‖²+(30/255)²), v=‖X−ortalama(X)‖² alınır. Altı terim sırayla aşağıdadır.

- R, G ve B için ayrı ayrı h·(b−b/√(1+16b²))
- h·a_B/(1+8X_B)
- h·t_B·|t_B|/(1/32+X_B+|t_B|)
- h·ortalama(t)·v/(v+(18/255)²)

Son altı katsayı `sprigfit.features(x,p,"signed")` eğimleridir. Renk terimi C'nin kanal ortalaması sıfır. Ham çıktı Q+g·1+C, sınırlı çıktı Q+`rgbprojection.protect(Q,g·1+C)`. Yeni çıktılara ortak kod taşıması uygulanmıyor.

X ve Q sabitken P'nin tek kanalını 1/255 artırdım. Ham RGB değişiminin kod cinsinden iki ayrı değeri var. Parlaklık değişimi Δg, Signed eğrisinin değişen kanaldaki merkezleme öncesi artışı Δc ise değerler Δg+2Δc/3 ve Δg−Δc/3. İkinci değer iki kanalda eşit. İki farklı değere eşit ağırlık verildi. Bu sonlu farklar z, ağırlıklarda doğrusaldır. SLSQP ile küçültülen ifade

```
τ + α · ortalama(max(|z| − 0,75, 0)²)
```

Burada τ, 15 ham karesel kısıt artığının her birine son işlem payı eklendikten sonraki üst sınır. Başlangıç payı Signed'ın önceki yedi aşamasındaki en büyük artık ile ham artık farkı. Eğimler [0,1] içinde, katsayılar 1/8192 ızgarasına yuvarlanıyor. Eşikler yuvarlamadan sonra yedi aşamada doğrudan yeniden ölçüldü. Dokuz çözümün tamamı ilk denemede 105 koşulu sağladı. Konvekslik veya küresel eniyilik varsayılmadı.

İlk sekiz koşu 4.096 yapay merkezde 12.288 P adımı kullanıyor. Daha geniş `broad` koşusunda aynı ceza ile 32.768 ek merkez var. Tohumlar 2241673 ve 2241675. Tohum 2241674 ile oluşturulan 16.384 merkez ilk denemelerden sonra genişletme kararında ve seçimde kullanıldı. Bu set, ayar verisidir. Seçim, koşulları geçenler içinde sırasıyla bir kodu aşan adım sayısı, tepe ve tepe değerlerinin kareli ortalamasının kareköküyle yapıldı. `freeze` kaydı bu aşamada sabitlendi. Eski bankadaki sonuçlar daha sonra hesaplandı.

| Çözüm | α | Eğitimde aşım | Seçimde aşım / 49.152 | Seçimde tepe |
|---|---:|---:|---:|---:|
| Signed kontrolü | — | 589 | 2.616 | 1,993 |
| plain | 0 | 3.699 | 14.850 | 22,032 |
| mild | 0,5 | 145 | 591 | 5,442 |
| strong | 3 | 49 | 176 | 4,575 |
| steep | 16 | 12 | 77 | 3,602 |
| high | 80 | 2 | 35 | 2,811 |
| tight | 400 | 0 | 12 | 1,951 |
| firm | 2.000 | 0 | 4 | 1,522 |
| limit | 10.000 | 0 | 4 | 1,406 |
| broad | 10.000 | 0 / 110.592 | 1 | 1,167 |

## Görüntü koşulları

`stylepair.no_loss` düzeninde her stilde N1 ve N3 uzaklıkları V3'ün altında, X ve Q uzaklıkları V3'ün üstünde olmalı. Birleşik N1 ≤ 7,46, X ≥ 14,03 ve Q ≥ 1,94. Ham, kutu, güvenlik sınırı uygulanmış kutu, iki FP16 ve iki RGB8 çıktısında `broad` için en büyük karesel artık −0,012113. Aşağıdaki sayılar güvenlik sınırı eklenmeden saklanan FP16 → RGB8 çıktısının RMS değerleridir.

| Stil | N1 | X | Q | N3 |
|---|---:|---:|---:|---:|
| standard | 7,582232 | 13,997003 | 1,914948 | 4,251955 |
| natural | 7,730107 | 14,223077 | 2,095958 | 4,085717 |
| cinematic | 7,042603 | 13,893515 | 1,890630 | 3,232531 |
| Birleşik | 7,457503 | 14,038539 | 1,969310 | 3,882502 |

Bu kısıtlar her pikselin rengini korumuyor. Q ve N3'ün birebir eşit olduğu yerlerde ‖(R−G,B−G)‖ azalan piksel sayıları kutuda 1.860 / 12.929 / 15.094, RGB8'de 1.176 / 7.440 / 9.499 (stil sırası tablodaki gibi).

## Seçimden sonraki eski tanı bankası

`test_nullprobe` 32.768 merkez, üç kanal, iki işaret kullanıyor. P ve Q'da birer kodluk ayrı hareketler, üçüncü durumda aynı kanalda eşit ve ters hareketler var. Her ölçütün kendi V3 FP16 → RGB8 çıktısı değişmeyen alt kümesinde, bir kodu aşan olay sayıları verildi. RGB için en büyük mutlak kanal değişimi, renk için R−G ve B−G değişimlerinin en büyük mutlak değeri alındı. Hücrelerde sırasıyla ham / kutu / RGB8 var. `common/16` kontrolünde kutudan sonra ortak kod taşıması da var. Tüm kontrol alanları `evidence/crossstep.json` ile karşılaştırıldı.

| Ölçüt | Hareket | V3 sabit | common/16 | Signed | broad |
|---|---|---:|---:|---:|---:|
| RGB | P | 162.170 | 2920/645/388 | 3115/698/126 | **0/0/0** |
| RGB | Q | 2.302 | 555/467/179 | 551/458/181 | 1189/879/211 |
| RGB | Ters | 2.424 | 811/532/258 | 830/535/294 | 1310/937/325 |
| Renk | P | 162.196 | 0/0/0 | 0/0/313 | 0/0/460 |
| Renk | Q | 2.424 | 0/1/0 | 0/1/307 | 0/1/249 |
| Renk | Ters | 2.695 | 0/0/0 | 0/0/267 | 0/0/293 |

P hareketinde bir RGB kanalı bir kod artarken diğeri bir kod azalabilir. Aralarındaki fark iki kod eder. Bu nedenle sıfır RGB aşımıyla birlikte RGB8 renk aşımı görülebiliyor. `broad` için P renk aşımının 460'ı da RGB8'e yuvarlama sırasında oluştu. Kısıt sadece ham P değişimine ceza veriyor. Q, ters yön ve son yuvarlama için bir sınır kanıtlamıyor.

## Yeniden üretim

`odak` dizininde aşağıdaki komutlar dosya yazmadan çalışır. Son komut eğitimi ve eski bankayı baştan üretip kaydın tamamıyla karşılaştırır.

```bash
source /workspace/scratch/env.sh
taskset -c 1 python3 -B test_branchfit.py
taskset -c 1 python3 -B branchfit.py --rerun
taskset -c 1 python3 -B branchfit.py --train /workspace/scratch/data
```

Kayıt SHA-256 değeri `081cc4f369f2b1e1f5ef24c333e528350a3de2b1732a31e6160e5fac6d884166`. Kaynak özetleri kaydın `pins` alanında. İki dolaylı bağımlılığın ek özetleri aşağıda.

```text
65bd020440e4d083f20b0949209f15932a2d72dbeb2c8074c09f65f9645d049d  bandbasis.py
7ccf1e21e7eddb0f84064c162e934ae020862d55a26e5edce8f407d46e01ba62  arborstep.py
```
