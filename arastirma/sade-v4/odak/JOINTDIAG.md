# 3,00 · Önceki merkez işaretinin etkisi

**Önceki merkez işaretiyle yeni renk adımı sayısı Facet’te 982, Rivet’te 471, Relief’te 527 azaldı.** Bu üç yöntemde de duruş hatası sekiz koşulun tamamında işaret kapalıyken ölçülenden düşük çıktı. İlk açık karede mutlak hata toplamı hiçbir koşulda değişmedi. Dalgalanma hâlâ V3’ten sırasıyla 4, 4 ve 6 koşulda yüksek. İşareti kullanmayan Plane’in tüm kareleri aynı kaldı.

[Çapraz hareket deneyini](DIAGONAL.md) aynı sahne ve aynı eşiklerle iki kez çalıştırdık. [6cad77a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/6cad77a065b36c963f71342c44257642e0a263ba) kaydındaki Plane, Facet, Rivet ve Relief için ilk koşu özgün hesabı kullandı. İkincisinde dört geçici gölgelendiriciden yalnız şu satır çıkarıldı.

```glsl
    if (slow && speed<.25) v4_change=v4_abs(here-before[0]);
```

[Özgün hesap](jointshader.py) yavaş harekette merkezdeki önceki renk ile şimdiki renk arasındaki en büyük mutlak kanal farkını ölçüyor. Facet, Rivet ve Relief bu değer yarım kodu geçmediğinde ilgili geçmiş düzeltmesini kapatıyor. Üç koda kadar katsayı kademeli artıyor. Satır çıkarılınca `v4_change` başlangıç değeri −1’de kalıyor ve katsayı 1 oluyor. Diğer güven, yaş ve hareket hesapları korunuyor. Plane bu katsayıyı kullanmadığı için bağımsız bir kontrol sağlıyor.

## Kapsam

İki vekil ağ, iki duvar ve iki hareket vektörü durumu sekiz koşul oluşturuyor. 384 × 216 çözünürlükte eğik ve yarıklı bir nesne ilerliyor, iki kare boyunca duruyor ve geri dönüyor. Her koşulda aynı yöntem için nesneli ve boş görüntü ayrı oynatılıyor. Her koşuda 8 koşul × 8 yöntem × 2 görüntü dizisi × 12 kare = 1.536 kare var. İki koşu aynı girdileri tekrar ediyor. Yerel yazılımsal Vulkan ölçümleri önceki GitHub Actions toplamlarına eklenmedi. Fiziksel hız veya oyun içi kabul sonucu vermiyor.

İz, açılmanın ilk üç karesinde boş ve nesneli diziler arasındaki mutlak RGB8 kanal farkını ölçüyor. Dalgalanma, ikinci ve üçüncü karelerde işaretli farkın ardışık kareler arasındaki mutlak değişimi. Duruş sütunu aynı değişimi 7 ve 8 numaralı karelerdeki açık merkezlerde ölçüyor. Henüz örtülmeyen alanda mutlak kanal farkı ölçülüyor. Kare numaraları sıfırdan başlıyor.

Yeni adım için merkez ardışık iki karede açık ve V3’te R−G ile B−G sabit olmalı. Yöntemde bu iki farktan birindeki değişim bir kodu aştığında bir olay sayılıyor. Aynı konum farklı karelerde yeniden sayılabilir. Sekiz koşulda toplam 5.983.618 uygun geçiş var. Tepe, bu geçişlerdeki en yüksek renk adımıdır.

## Özgün sonuçlar

İlk beş ölçü sekiz koşulun ortalamasıdır. Parantezler V3’ten kötü koşulları sayıyor. Son iki sütun toplam ve en yüksek değerdir.

| Yöntem | İz | İlk kare | Dalgalanma | Duruş | Henüz örtülmedi | Yeni adım | Tepe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V3 | 1,11370 (0) | 1,28988 (0) | 0,45176 (0) | 0,07389 (0) | 0,05139 (0) | 0 | 0 |
| Shield | 1,05044 (2) | 1,22806 (4) | 0,47901 (5) | 0,06492 (0) | 0,04201 (0) | 8.832 | 8 |
| Track | 1,08798 (4) | 1,29961 (6) | 0,52695 (8) | 0,06737 (0) | 0,04211 (0) | 9.537 | 22 |
| Settle | 1,13478 (6) | 1,35898 (8) | 0,54718 (8) | 0,07174 (2) | 0,04385 (0) | 17.893 | 14 |
| Plane | 1,01792 (2) | 1,21581 (4) | 0,48054 (8) | 0,06314 (0) | 0,03922 (0) | 13.367 | 14 |
| Facet | 1,04869 (4) | 1,23936 (4) | 0,48295 (4) | 0,06378 (0) | 0,04072 (0) | 13.223 | 10 |
| Rivet | 1,04078 (4) | 1,23225 (2) | 0,48138 (4) | 0,06252 (0) | 0,04028 (0) | 12.234 | 8 |
| Relief | 1,02110 (2) | 1,22086 (2) | 0,48131 (6) | 0,06098 (0) | 0,03930 (0) | 13.676 | 10 |

## Merkez işareti kapalıyken

| Yöntem | İz | İlk kare | Dalgalanma | Duruş | Henüz örtülmedi | Yeni adım | Tepe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Plane | 1,01792 (2) | 1,21581 (4) | 0,48054 (8) | 0,06314 (0) | 0,03922 (0) | 13.367 | 14 |
| Facet | 1,04888 (4) | 1,23936 (4) | 0,48380 (4) | 0,06639 (0) | 0,04093 (0) | 14.205 | 13 |
| Rivet | 1,04081 (4) | 1,23225 (2) | 0,48227 (4) | 0,06466 (0) | 0,04048 (0) | 12.705 | 8 |
| Relief | 1,02114 (2) | 1,22086 (2) | 0,48247 (6) | 0,06326 (0) | 0,03952 (0) | 14.203 | 10 |

## İşaret açılınca aynı koşuldaki fark

Hücrelerde özgün değer eksi işaret kapalıyken ölçülen değer var. Negatif fark daha düşük hata veya olay sayısı demek. Parantezler azalan / artan koşul sayısını veriyor. Kalan koşullarda değer değişmedi. Son iki sütunda fark toplam ve tepe değerleri üzerinden, koşul sayıları her koşulun kendi toplamı ve tepesi üzerinden hesaplandı.

| Yöntem | İz | İlk kare | Dalgalanma | Duruş | Henüz örtülmedi | Yeni adım | Tepe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Plane | 0,00000 (0/0) | 0,00000 (0/0) | 0,00000 (0/0) | 0,00000 (0/0) | 0,00000 (0/0) | 0 (0/0) | 0 (0/0) |
| Facet | -0,00019 (6/2) | 0,00000 (0/0) | -0,00085 (8/0) | -0,00262 (8/0) | -0,00021 (6/2) | -982 (8/0) | -3 (3/0) |
| Rivet | -0,00002 (4/4) | 0,00000 (0/0) | -0,00090 (8/0) | -0,00215 (8/0) | -0,00020 (6/2) | -471 (6/0) | 0 (3/0) |
| Relief | -0,00003 (6/2) | 0,00000 (0/0) | -0,00117 (7/0) | -0,00228 (8/0) | -0,00022 (8/0) | -527 (8/0) | 0 (2/0) |

Rivet’in iz hatası sekiz koşulun dördünde azaldı, diğer dördünde arttı. Facet ve Relief’te iz hatası altı koşulda azalırken iki koşulda arttı. Olay sayılarındaki farklar net değişimdir. Bu sayılardan tek tek hangi pikselde kaç adımın düzeldiği çıkarılamaz.

## Denetim ve tekrar

[Betik](jointdiag.py), [önceki yerel denetimin](repeatdiag.py) yöntemini kullanıyor. [Sahne](diagonal.cpp), kılavuzlar, koşul sırası, giriş eşitliği, çağrı sayısı ve [puanlama](diacheck.py) aynı kaldı. Geçici sürücüye yalnız zaten okunmuş olan RGB8 karelerini kaydeden bir gözlem eklendi. Her yöntem için nesneli ve boş dizilerde 12 karenin tamamı karşılaştırıldı.

- V3, Shield, Track ve Settle’ın iki vekildeki sekiz koşulun her birinde 50 alanı, kaynak özetleri ve iki SPIR-V sürümü [önceki kayıtla](evidence/diagonal.json) birebir eşleşti.
- İki yeni koşu arasında dört kontrol ve Plane için 80 dizi, toplam 960 kare bayt bayt eşleşti. Plane’in kaynak ve SPIR-V özetleri değiştiği halde RGB8 çıktısı değişmedi.
- Sekiz yöntemin 64 boş duvar dizisi iki koşuda aynıydı. Facet, Rivet ve Relief’in nesneli sekizer dizisinde en az bir RGB8 değeri değişti.
- Özgün kaynakların [derleme kaydıyla](evidence/cost-jointfit.json) eşleşmesi ve karşı koşuda her yeni gölgelendiricinin yalnız yukarıdaki satır kadar değişmesi doğrulandı. Doğrulama katmanı hata bildirmedi.

[Sayısal kayıtta](evidence/diagonal_jointfit.json) özgün ölçüler `samples`, işaretsiz ölçüler `disabled.samples` altında. `clips` her 12 karelik RGB8 dizisinin SHA-256 özetlerini özgün / kapalı sırasıyla saklıyor. Geçici görüntü dosyaları işlem sonunda siliniyor.

[Ortamı hazırladıktan](REPLAY.md) sonra Odak dizininde çalıştırın. `V3DIR`, arşivle eşleşen V3 SPIR-V dosyalarını içeren dizindir.

```sh
export LP_NUM_THREADS=2
python3 -B jointdiag.py "$V3DIR"
python3 -B jointdiag.py
```

İlk komut iki tam koşuyu yeniden üretir. İkinci komut yalnız mevcut kayıttaki kontrolleri ve puanları doğrular. Piksel düzeyinde karşılaştırmayı ve geçici gölgelendiriciler arasındaki tek satır farkını yeniden sınamak için ilk komut gerekir.
