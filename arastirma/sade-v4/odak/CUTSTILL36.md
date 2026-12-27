# Cut 36 · Görüntü durduktan sonra kalan renk adımları

**Pawl'ın dört kolda tekrarlanan 110 ve 59 yeni renk adımının tamamı ilk üç geçişte bitiyor.** Pinion, Heddle ve Pawl'ın incelenen RGB8 çıktıları birbirine eşit. Aynı yöntemin C, A, B ve J kolları da eşit. Bu sonuç geçmiş renkler arasındaki B−A farkı sıfırken ortak bir hareketin etkisinin çıktıda kalabildiğini gösteriyor.

[Cut 33 ön kaydı](CUT33-PLAN.md) · [Sabit puan](evidence/cut34_score.json) · [Tanı](cutstill36.py) · [Kayıt](evidence/cutstill36.json) · [Testler](test_cutstill36.py)

Güç 3,00. Her ağ ve yöntem için j=96…127 karelerinde sabit ekranda 214×118 merkez izlendi. Hedef kareler j=97…127, kol başına 782.812 merkez-adım. 95→96 girişi dışarıda. 95'in RGB'si 96'ya eşit olsa da hareket düzlemi değişiyor. 96'dan itibaren RGB, vektör ve derinlik baytları aynı. A′ tam tekrar. Kol ve yöntem eşitlikleri yalnız bu iç alan ve zaman aralığındaki gözlemdir. Kopyaları bağımsız örnek saymıyoruz.

## Sıçramalar ve kalıntı

Bir adımda V3'ün R−G ve B−G değişimi sıfır, yöntemin karşıt renk bileşenlerinden en az birindeki mutlak değişim bir koddan büyükse bir yeni olay sayılır. İki kanalda eşik aşılması tek olaydır. V3 tanım gereği kendine karşı sıfır olay verir.

| Her bir kol için | İlk ağ, base | İkinci ağ, alt |
|---|---:|---:|
| j=97, 98, 99 olayları | 69, 36, 5 | 26, 32, 1 |
| Tek / çift hedef kare | 74 / 36 | 27 / 32 |
| Ayrı yer / iki kez görülen yer | 102 / 8 | 57 / 2 |
| V3 RGB'si de tamamen sabit olay | 37 | 19 |
| Ardışık iki olay / ters yön / tam RGB dönüşü | 7 / 7 / 3 | 2 / 2 / 0 |
| Toplam RGB adım enerjisi V3 → Pawl | 135.184 → 19.427 | 145.438 → 32.847 |
| Toplam karşıt renk adım enerjisi V3 → Pawl | 67.214 → 15.070 | 94.463 → 30.912 |
| Yalnız yeni olayların karşıt renk enerjisi | 1.219 | 365 |

Tek ve çift sayımında hedef kare yuvası esas alınır. Duruşun ilk adımı daima tek fazda gerçekleştiğinden zaman ve fazın bağımsız etkisi bu kayıttan ayrılamaz. Ters yön iki ardışık karşıt renk adımının iç çarpımının negatifliğidir. Tam dönüşte iki adımın RGB toplamı sıfır. İki ağda ortak yedi ekran adresi, aynı anda ortak altı olay var.

### Ne zaman duruyor?

j=100'den itibaren yeni olay yok. Gözlenen son 27 karede (101…127) her yöntem iki kare arayla tam tekrar ediyor. İlk ağda j=126→127 için V3 yalnız (169,78)'de maviyi 9'dan 8'e indiriyor. Diğer üçü (148,53)'te maviyi 6'dan 5'e, (205,56)'da kırmızıyı 27'den 28'e taşıyor. İkinci ağ aynı aralıkta tamamen sabit. Süren tek kodluk salınımlarla ilk üç geçişteki yeni olayların adres kesişimi sıfır.

Son çift ve tek kareyi kendi fazında geriye tekrarlayarak elde edilen dizinin adımı p, gerçek adım u olsun. Tüm duruş için `Σ‖u‖² = Σ‖p‖² + Σ‖u−p‖² + 2Σp·(u−p)`. İlk ağ Pawl'da bu toplam 62 + 19.365 + 0, V3'te 31 + 135.153 + 0. İkinci ağda p her yerde sıfır. Bu geriye dönük ayrım gözlenen son çifti kullanır. Gizli ağ durumunun aynı kaldığını veya sonraki karelerde sonsuza kadar tekrarı kanıtlamaz.

## Yerel tepe ve hareketin son izi

| Ölçüm, kod² | base | alt |
|---|---|---|
| Yeni olaylarda en yüksek karşıt renk enerjisi | 40, (56,89) | 29, (47,89) |
| Yeni olaylarla sınırlı en yüksek 5×5 toplamı | 132, (57,87) | 58, (46,87) |
| Tüm alanda en büyük aynı konumlu RGB enerji artışı | +52, (70,54) | +47, (68,77) |
| Tüm alanda en büyük aynı konumlu 5×5 RGB enerji artışı | +253, (54,90) | +221, (69,89) |

Tablodaki tüm tepeler j=97'de. Parantezler ekran konumu veya tam pencerenin merkezi. Olayla sınırlı pencerede diğer pikseller sıfırlanır. En yoğun pencerelerde ilk ağda 6 (j=97), ikinci ağda 7 olay (j=98) var. İki tekil renk tepesinde de oyun RGB'si (11,15,20). Pawl ilk ağda (1,8,1) → (6,7,2), ikincide (14,19,24) → (10,20,23). V3 her ikisinde de tamamen sabit.

j=95'te merkezin vektörü yalnız 68 ve 8 olayda hareketli. Son 16 karelik çevrimde merkezin RGB'si hiç değişmeyen yerlerde dahi 17 ve 6 olay var. Olaylar görüldükten sonra son üç hareket adımının (hedef 93, 94, 95) oyun RGB değişimlerine baktık.

| Bu üç adımda en az bir RGB değişimi | Kapsanan merkez | base olayı | alt olayı |
|---|---:|---:|---:|
| Tek merkez | 8.140 | 93/110 | 53/59 |
| 3×3 çevre | 8.776 | 110/110 | 58/59 |
| 5×5 çevre | 9.264 | 110/110 | 59/59 |

5×5 koşulu V3 renginin sabit olduğu 265.115 ve 267.393 adımı da kapsıyor. Tek başına fazla geniş. Çevredeki son hareket, iki fazın farklı zamanlarda yenilenmesiyle geçici bir renk yönü hatası bırakabilir. Çıktılar bu varsayımla uyumlu. Eski renk geçmişini değiştiren J−A ve B−J ile temiz başlangıç karşılaştırmalarının da sıfır olması, gizli durumun veya belirli bir komşunun neden olduğunu kanıtlamıyor. Sonraki bağımsız deneyde aynı duruşu ters başlangıç fazıyla ve ayrı kenar hızlarıyla sınamak bu açıklamayı ayırmaya yardımcı olur. Yeni eşik veya kabul kararı yok.

## Tekrar

```sh
nice -n 10 taskset -c 0 python3 -B -m unittest -v test_cutstill36
nice -n 10 taskset -c 0 python3 -B cutstill36.py /workspace/scratch/cut34a/run
```

İlk komut dört yapay sınama ve kayıt denetimini çalıştırır. İkinci komut hazırlık, çekim, puan, iki ağın ham izleri, günlükler, yöntem ve kol özetlerini denetler. [Özgün günlük doğrulaması](cutfix35.py) ve A/A′ tekrarı zorunlu. Giriş düzlemlerinin bütün SHA-256 değerleri, son çevrimin tarifi, renk olaylarının ve RGB adım enerjisinin her duruş satırı ve kollar arası altı karşılaştırma kontrol edilir. Sadece tanı kaydı yeniden hesaplanıp bayt düzeyinde eşlenir. `--record` kayıt yokken ilk kez yazmak içindir. Vulkan çağrısı, yeni çekim veya tüm puanı yeniden hesaplama yok.
