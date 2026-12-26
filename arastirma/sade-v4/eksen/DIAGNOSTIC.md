# Glide 3.00 · Rengin geçtiği iki yolu ayırma

Çizgi yaklaşırken en büyük etki komşu görüntüden geliyor. Çizgi uzaklaşınca yalıtılmış merkezde kalan renk farkı ise komşu ilk geçiş katkısından taşınıyor. Sonuç iki vekil modeldeki CPU deneyine aittir.

## Müdahale

Her karenin geçmişi, testi yapılan yöntemden bağımsız olarak yalnız bir kez hesaplanır. Glide’a verilen iki komşu ortalaması bu işlemden sonra değiştirilir. Sonuç geçmişe geri beslenmez. Eş parlaklıkta iki çizgi ve çizgisiz duvar aynı zaman sırasıyla işlenir.

- N, dört komşunun ilk geçişteki katkı ortalamasıdır. Formülde merkez katkısı çıkarılarak N−A elde edilir.
- M, dört komşunun görüntü ortalamasıdır. Formülde merkez görüntüsü çıkarılarak M−X elde edilir.
- Sabitlenen değerler aynı karenin boş duvarından alınır. Doku korunur. Her iki değer sabit, yalnız N serbest, yalnız M serbest ve her ikisi serbest olmak üzere dört durum ölçülür. Yalnız serbest olan ortalama hareketli çizgiyi görür.
- Yalıtılmış durumda çizginin geçmediği piksellerin merkez ve geçmiş girdileri de boş duvardan alınır. Normal akışta merkez ve geçmiş doğal tepki verir. Bu yüzden normal akışta komşular sabitken dahi bir miktar fark vardır.
- Ölçülen merkezlerin parlaklığı 28 kodu aşmadığından ortak kenar katsayısı 1’dir. M’nin ikinci bir yoldan etkisi bu sahnede yoktur.

## Koyu duvarın iç bölgesi

Değerler FP16 ve ardından RGB8’e yuvarlandıktan sonra eş parlaklıktaki iki çizginin R−G ve B−G farkının kareler arası RMS değişimidir. Birim 8 bit renk kodudur. Her durumun RMS değeri hesaplanıp durumların ortalaması alınır. Dikeyde 16, yatayda 64 durum aynı bölgeye karşılık gelir.

| Deney | V3 | İkisi sabit | Yalnız N | Yalnız M | Glide | Etkileşim |
|---|---:|---:|---:|---:|---:|---:|
| Dikey, yalıtılmış | 0 | 0 | 0,5148 | 1,0469 | 1,1499 | 0,5439 |
| Yatay, yalıtılmış | 0 | 0 | 0,3428 | 1,1152 | 1,1815 | 0,3855 |
| Dikey, normal | 3,3602 | 3,4198 | 3,4636 | 3,1790 | 3,1458 | 0,5192 |
| Yatay, normal | 2,0714 | 2,1752 | 2,1696 | 2,0794 | 2,0582 | 0,2725 |

Etkileşim, her örneğin işaretli değişiminde **Glide − yalnız N − yalnız M + ikisi sabit** ifadesinin RMS büyüklüğüdür. Tablodaki ortalamalar toplanarak bulunamaz. Ham hesapta yalıtılmış etkileşim dikeyde 0,3931 ve yatayda 0,2148 olduğu için renk koduna yuvarlamadan önce de mevcuttur.

Normal akışın iç bölgesinde V3 sabitken bir kodu aşan yeni adımlar, N boş duvar değerindeyken dikeyde 230’dan 42’ye, yatayda 234’ten 150’ye düşer. Deneyde boş duvar biliniyor. Bu müdahale oyunda aynı şekilde kullanılamaz.

## Çizgi komşudan çıktıktan sonra

Aşağıdaki sayılar yalıtılmış merkezdeki **kalan renk farkını** gösterir. Yukarıdaki kareler arası adım ölçüsünden ayrıdır. Bu tabloda her sıranın tüm örnekleri birlikte RMS hesabına girer. İlk boş kare, çizginin doğrudan komşudan ayrıldığı ilk karedir.

| Hareket | İlk boş karede güncellenen geçiş | İlk boş kare | İkinci | Üçüncü |
|---|---|---:|---:|---:|
| Dikey | A | 0,8188 | 0,8188 | 0 |
| Dikey | B | 1,0085 | 0 | 0 |
| Yatay | A | 0,8404 | 0,8404 | 0 |
| Yatay | B | 1,0000 | 0 | 0 |

Çizgi ayrıldıktan sonra M serbestken tek başına fark üretmiyor. N serbestken tam Glide farkı aynen oluşuyor. İlk boş karede A güncellenirse komşunun çevresinde hâlâ görünen çizgi, vekil modelin yeni A katkısını etkileyebiliyor. Sonraki B sırasında bu A tekrar kullanılıyor. İlk boş kare B sırasına denk gelirse bir önceki A taşınıyor ve iz bu sahnelerde bir sonraki A güncellemesinde bitiyor. Bu gözlem, yalnız B sırasında müdahale etmenin yetersiz kalabileceğini gösteriyor. Gerçek oyun için azami iz süresi vermez.

## Tekrar

```bash
python3 -B diagnostic.py --out evidence/diagnostic.json
```

Dosya omuz ile kardeş dizinde çalışır. Başka bir konumdan çalıştırılırsa `--root` ile omuz, bagimsiz ve koruma klasörlerini içeren kök dizin verilir. Hesaplar için NumPy yeterlidir. Ham ve yuvarlanmış sonuçlar ayrı kaydedilir. Önceki omuz deneyinin iki JSON dosyası mevcutsa tüm V3 ve tam Glide adım değerleri ve bir kodu aşan yeni adım sayıları durum bazında doğrulanır. Dosya dizilerinin sırası V3, ikisi sabit, yalnız N, yalnız M, ikisi serbest şeklindedir. exit0 ve exit1 ilk boş karenin A ve B sırasına denk geldiği üç karelik gruplardır.
