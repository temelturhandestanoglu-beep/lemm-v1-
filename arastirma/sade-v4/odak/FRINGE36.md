# Saçak · ilk açılmada aynı komşuyu kullanan iki renk kenarı

**3,00 · ikinci ağ · warm_near/jitter_offset · (259,82).** Mast, Davit ve Cleat'te 2. kareye yazılan **1.337** enerjinin kaynağı 1. karenin örtücülü çıkışıdır. Pinion'a göre ilk RGB farkı (+37,−6,−7). İkinci kareden başlayarak kalan beş olay örneği ve altı temiz örneğin tamamı Pinion ile aynı. Üç yöntemin bu merkezdeki sonucu Heddle ve Flax'ta da var.

## İmzalı hareket

Kareler ve adres sırası sıfırdan, açık yaşlar birden başlıyor. Sıra 1.697'de ilk açılma 1. kare. Her yöntem kendi temiz eşine göre karşılaştırıldı. Olaydan temiz eşi çıkarınca kalan fark r, hareket d = r₂ − r₁, enerji d·d. Aşağıdaki temiz değerler iki uçta aynı.

| Yöntem | Olay, yaş 1 → 2 | Temiz | d | Enerji |
|---|---|---|---|---:|
| V3 | 13,34,72 → 14,34,69 | 8,35,69 | +1,0,−3 | 10 |
| Pinion, Satin, Shuttle | 17,36,74 → 18,35,71 | 12,36,72 | +1,−1,−3 | 11 |
| Plait, Twill | 54,30,67 → 15,36,71 | 12,36,72 | −39,+6,+4 | 1.573 |
| Weft, Purl, Heddle, Flax, Mast, Davit, Cleat | 54,30,67 → 18,35,71 | 12,36,72 | −36,+5,+4 | 1.337 |

Plait ve Twill'in ilk çıkışı aynı, ikinci çıkışı farklı. [Grup reddi](REJECT29.md) korunuyor. Mast'ın farkı (42,−6,−5) → (6,−1,−1) → (0,0,0). 1.337'nin 1.296'sı kırmızı kanal. V3'ün olay renk adımı (Δ(R−G), Δ(B−G)) = (+1,−3), Mast'ın (−41,−1). Bu nedenle bu kayıp **V3 rengi sabitken** sayılan yeni sıçramalara girmez.

## 5×5 alandaki ilişki

2. karede (258,84) merkezli aynı açık yaştaki 25 örneğin toplamları V3 576, Pinion ve Satin 1.968, Heddle ve Flax 4.422, Mast, Davit ve Cleat 3.403. Bu alan hem Mast'ın en yüksek toplamına hem de V3'e göre en yüksek ek kayba (+2.827) sahip. Pinion'a göre enerjisi değişen dört konum şöyle.

| Konum | Pinion | Mast | Fark | Geometrik olarak uygun düz komşu |
|---|---:|---:|---:|---|
| (259,82) | 11 | 1.337 | +1.326 | (260,82) |
| (260,83) | 10 | 1.130 | +1.120 | (260,82) |
| (260,82) | 1.065 | 46 | −1.019 | yok, merkez zaten düz |
| (260,84) | 18 | 26 | +8 | (261,84) |

İki büyük kayıp **aynı tek dayanağa** komşu. Her ikisinde açık giriş (14,33,88), diğer renk (62,26,16). Dört eksen komşusundan yalnızca (260,82) kendisi ve kendi dört komşusuyla merkez tonunu taşıyor. [Heddle ve Flax](HEDDLE32-PLAN.md) için bir geçerli gözlem yeterli, Satin'in istediği iki gözlem burada geometrik olarak olanaksız. [Mast](MAST35-PLAN.md) düz merkezin ilk olay değerini (42,32,82)'den (16,34,85)'e indirirken iki kenarın Heddle çıktısı korunuyor. Bu koşuldaki 50.916 olay örneğinde Heddle ile Mast arasında yalnızca **bir** RGB değişikliği var, temiz eşte hiç yok. Kenar tepkisini belirleyen ölçümün geçerliliğini, eğimi ve güveni son RGB8 baytlarından doğrudan göremiyoruz. Tek düz dayanağın kendi hatasının iki kenarda tekrarlanması, iç izde sınanabilecek bir açıklama.

## Eşlerin ayrımı

Önceki karede merkezin 16 alt örneğinden 13'ü uzak örtücüyle kaplı. Hareket vektörü (0,0), ilk açılmada derinlik 0,5625'ten 0,8125'e geçiyor. Merkezde bozuk vektör yok. Aynı dünya noktası kaydırmasız (252,77), (+7,+5) ile (259,82). İki konum farklı 16×16 gruplarına düşüyor.

| Mast, Davit, Cleat ve Heddle enerjisi | clear | jitter | offset | jitter_offset |
|---|---:|---:|---:|---:|
| warm_near | 5 | 5 | 1.266 | 1.337 |
| cool_near | 5 | 5 | 601 | 610 |

Pinion ve Satin sekiz eşte de 11. Her palet içinde 0, 1 ve 2. karelerde merkez çevresindeki hizalanmış 13×13 girdi yamalarının RGBA, hareket ve derinlik baytları aynı. Kaydırma, kusursuz vektörlerle de ağır kaybı ortaya çıkarıyor. Bu gözlem tek başına grup sınırının veya uzaktaki hareketin etkisini kanıtlamıyor.

Koşulun 2. karesinde 1.388 geçişte Mast 21.282, V3 13.171, Pinion 21.157. Tüm 42.430 geçişte Mast'ın V3'e göre toplam enerji değişimi −69.884, Pinion'a göre −10.938. Toplam kazanım yerel tepeyi gizliyor. Bu bir geliştirme tanısı. Yeni aday veya kabul kararı yok.

## Tekrar

Odak dizininde aşağıdaki komutlarla [kanıt](evidence/fringe36.json) denetlenir.

```sh
source /workspace/scratch/env.sh
taskset -c 0 nice -n 10 python3 -B -m unittest -v test_fringe36
taskset -c 0 nice -n 10 python3 -B fringe36.py
```

[Betik](fringe36.py) yalnız CPU'da 14 mevcut alt ağ arşivini okur. Varsayılan kök /workspace/scratch, başka konum için `--root` verilebilir. İlk kayıt için `--record` yalnız dosya yoksa yazar. 28 köken ve puan belgesinin birleşik SHA-256 özeti, sahne kaynakları, kayıt kopyaları, bütün alt.bin izleri, yöntem ve koşul baytları, imzalı farklar, yaş toplamları ve V3 eşliği doğrulanır. Hedef koşulun 49 yönteminde piksel ve 1.970 tam yamanın tepe sonuçları da eski puan kayıtlarına bağlanır. Yeni ağ çalıştırılmaz.
