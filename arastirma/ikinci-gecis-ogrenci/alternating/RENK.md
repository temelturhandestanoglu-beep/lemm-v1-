# Sade ekran kuralı ve hızlı ışık değişimi

22 Aralık 2026 · [Ön karar](RENK-PLAN.md) · [Sınavdan önce sabitlenen kod](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/2f402c7e9f16ed9dff7702b2669a1f5ee18148cb) · [12 eğitim seçeneği ve 18 dizi](RENK-TABLOLAR.md) · [Shader için işlem sırası ve tekrar](RENK-YONTEM.md)

**Hiçbir seçeneği önermiyorum.** Sabitlenen `c_scale` sekiz sınav koşulunun beşini geçemedi. Açılan yüzeyin ilk karesinde yerel renk hatası azaldı. Hızlı ışıkta kaybedilen renk doğruluğu bu kazancı aştı. Titreme iki grupta da yaklaşık %11 arttı.

[Çalışan deney sınıfı](sade_renk.py) özgün dosyanın yanına konur. `s = SadeRenk()` ile başlar ve her karede `s.kare(x, mv, ag)` çağrılır. Yalnız son ekran değişir. Yeni ağ eğitilmedi. Claude'un ilk dört karedeki geçiş deneyine, ürün koduna ve sürümlere dokunulmadı.

## Kabul kararı

Her hata kod² cinsindendir. Düşük değer daha iyi. Eşitlik kabul edildi. 8 ortak ve 10 yerel dizi kendi içlerinde piksel sayısına göre toplandı. [Kesin değerler ve denetim](color_verdict.json) yuvarlanmadan kullanıldı.

| Ölçü | Kontrol | Kontrol hatası | Aday | Fark | Karar |
|---|---|---:|---:|---:|---|
| Ortak 8 tam kare | Sade | 6,365 | 6,578 | +%3,36 | Kaldı |
| Yerel 10 tam kare | Sade | 21,100 | 21,712 | +%2,90 | Kaldı |
| Ortak 8 tüm renk | Ham | 2,365 | 1,667 | −%29,49 | Geçti |
| Yerel 10 tüm renk | Ham | 32,253 | 35,043 | +%8,65 | Kaldı |
| Ortak 8 titreme | Sade | 0,765 | 0,848 | +%10,89 | Kaldı |
| Yerel 10 titreme | Sade | 3,629 | 4,025 | +%10,90 | Kaldı |
| Eşlenmiş iz, ilk kare | Sade | 43,905 | 43,861 | −%0,10 | Geçti |
| Eşlenmiş iz, 1–6 | Sade | 26,811 | 26,660 | −%0,56 | Geçti |

Ortalamada iz farkı küçük. Üç çiftin birinde, 21 numaralı dizide, ilk kare iz hatası 64,33'ten 68,62'ye çıktı. 27 ve S1 satranç için nesnesiz eş yok. Ortak sekiz dizinin tamamında titreme yükseldi. Tüm görüntüde renk ham taşımayı 16/18 dizide geçti. 23 ve özellikle 27 bu koşulu kaçırdı. Tüm pikseller tek havuzda toplansa da aday 10,011 ile hamın 9,837 değerini aşıyor.

## Sorun nerede yoğunlaştı?

RGB ve titreme sütunlarında Sade → aday, renk sütunlarında üç yöntemin ayrı hatası gösteriliyor. Olay ve açılma satırları seçili piksel bölgesini, tam satırları bütün kareyi kapsıyor.

| Bölge | Piksel örneği | RGB | Ham renk | Sade renk | Aday renk | Titreme |
|---|---:|---:|---:|---:|---:|---:|
| Yerel 10, tam | 4.587.520 | 21,10 → 21,71 | 32,25 | 34,55 | 35,04 | 3,63 → 4,02 |
| Yerel 10, ilk açılma | 226.391 | 57,64 → 51,17 | 82,89 | 68,06 | 53,49 | 8,82 → 8,12 |
| Yerel 10, hızlı ışık | 49.586 | 207,13 → 286,80 | 254,92 | 225,40 | 335,80 | 23,85 → 35,96 |
| 27, tam | 458.752 | 84,77 → 84,03 | 211,85 | 271,26 | 272,71 | 15,91 → 15,23 |
| 27, ilk açılma | 29.238 | 163,05 → 113,89 | 320,70 | 414,15 | 305,79 | 28,35 → 22,73 |
| 27, hızlı ışık | 5.165 | 214,96 → 429,60 | 429,99 | 656,07 | 1.403,05 | 14,84 → 10,41 |
| Ortak 8, tam | 13.762.560 | 6,36 → 6,58 | 2,36 | 1,59 | 1,67 | 0,76 → 0,85 |
| Ortak 8, ilk açılma | 50.972 | 48,72 → 51,17 | 98,25 | 13,91 | 17,19 | 5,70 → 6,02 |
| S1 satranç, tam | 1.720.320 | 18,45 → 19,14 | 3,18 | 2,37 | 2,45 | 1,82 → 2,10 |
| S1 satranç, ilk açılma | 4.660 | 204,33 → 201,16 | 40,18 | 11,51 | 11,27 | 7,88 → 7,80 |

**27'deki 34.403 olay örneğinin yalnız %15'i ışık değişimi.** Açılmadaki renk kazancı olay ortalamasından 92,10 kod² düşürüyor. Işıktaki kayıp aynı ortalamaya 112,14 kod² ekliyor. Toplam olay rengi 450,47'den 470,52'ye çıkıyor. Önceki 811,28 değeri [4 px tür yönteminin](SADE.md) aynı olay ölçüsüydü. 1.403,05 yalnız ışık alt grubudur.

27 tek başına, yerel ilk açılmadaki toplam renk kazancının yaklaşık %96'sını ve ışıktaki kaybın %70'ini açıklıyor. Duyarlılığı görmek için kayıtlı toplamdan bu diziyi çıkarınca kalan dokuz dizide ışık rengi yine 175,33'ten 211,71'e yükseliyor. Bu ek hesap karar için kullanılmadı. S1 satrançta açılmadan 4–6 kare sonra RGB 114,597'den 114,592'ye geldi. Eski sorun sürüyor.

**Işığı ayırmak ile doğru katkıyı kestirmek ayrı sorunlar.** Yerelde gerçek ışık örneklerinin %85,1'inde etkili ışık ağırlığı en az 0,5. Gerçek açılmada bu pay %0,33. 27'de sırasıyla %82,1 ve %0. Bunlar koşullu etkinlik oranları, genel sınıflandırma doğruluğunu ölçmüyor. Denenen ışık hem parlaklığı hem tonu değiştiriyor. Üç kanala aynı çarpanı uygulamak önceki katkının renk yönünü koruyor. Yeni ağ katkısının da bu yönde kalacağını varsaymak bu veride güvenilir çıkmadı. Tek sınav birleşiminin sonuçlarından her işlemin bağımsız etkisi çıkarılamaz.

## Eğitimde ayrıştırma

0–7 numaralı sekiz hareketli eğitim sahnesi ve sekiz nesnesiz tekrar kullanıldı. Son terimin ortak bileşeni her kanala aynı parlaklık değerini ekliyor. [Tüm sonuçlar](color_training.json) ayrı kayıtlı.

| Son terim ve dolgu | Tam RGB | Tam renk | Hızlı ışık rengi | Titreme | İz 1–6 |
|---|---:|---:|---:|---:|---:|
| a · özgün Sade | 12,47 | 12,78 | 237,15 | 2,54 | 16,29 |
| b · yalnız ortak | 12,19 | 12,33 | 153,01 | 2,63 | 16,36 |
| c · ortak 0,6 ve renk 0,3 | 11,84 | 11,60 | 139,20 | 2,45 | 15,74 |
| d · komşu renk yönü sınırı | 12,14 | 12,17 | 156,15 | 2,59 | 16,02 |
| c · ışıkta taşınanı koru | 14,10 | 13,96 | 357,83 | 3,38 | 16,31 |
| c · ışıkta oranla ölçekle | 13,46 | 13,60 | 324,20 | 3,10 | 16,29 |

İlk dört satır özgün dolguyu koruyan kontroller. c bu haliyle eğitim ortalamasında iyi çıktı. Işıkta da dolgu kullandığı için ikinci görevi karşılamadı ve sınava girmedi. Işıkta taşıma veya ölçekleme yapan sekiz birleşimin hiçbiri eğitim koşullarının tamamını geçemedi. Önceden belirlenen en büyük bağıl aşım kuralıyla yalnız `c_scale` teşhis için sabitlendi. Sınav sonrasında aday veya eşik değişmedi.

## Doğrulama ve sınırlar

- Büyük Silver CPU öğretmeni, otomatik maske açık. 18 dizi, 126 puanlanan kare, ayrıca 3 nesnesiz tekrar. Ortak dört kaynağın S0 ve S1 dizileri kullanıldı. World at War bu sekiz dizide yer almıyor.
- 231 ağ girdisi ve 420 A/B katkı dizisi özgün Sade ile birebir eşleşti. Kaydedilmiş özgün Sade ekranı ve iki katkısıyla en büyük fark sıfır. Geçmiş için aynı hizalama, ham ağ cevabı ve sayaç kullanıldı. Ağ yanıtı giriş eşitliği doğrulanan iki hesap arasında paylaşıldı.
- R1 ve R2 bağımsız tohumlarla çalıştı. Hata ortalama `(M−R1)×(M−R2)`. Renk R−G ve B−G, titreme hareketle hizalanmış ikinci fark, iz nesneli ve nesnesiz artık farkı. [Grup sayıları](color_summary.json) ve [dizi sayıları](color_clips.json) tam kesinlikle saklandı.
- 83 otomatik test geçti. Bunlar ve deney, gerçek oyunda görsel doğrulama veya RX 9070 XT maliyet ölçümü sağlamaz.

