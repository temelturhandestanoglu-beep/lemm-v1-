# Girdi ve geçmiş deneyinin sayısal dökümü

[Karar ve yorum](GIRDI.md) · [Yöntem, tekrar ve ölçü sözlüğü](GIRDI-YONTEM.md) · [Toplu JSON](gate_summary.json)

Dinamik sahneler yapay hareket içeriyor. Her dizide 3–9 arası yedi kareye puan verildi. R0 sütunları kare başına PSNR ortalaması, yüksek değer daha iyi. Diğer hata ölçüleri aksi belirtilmedikçe R1 ve R2 ile RGB çapraz hatasıdır. Birimi kod², küçük değer daha iyi. Çizgi ölçüsü sınırdaki komşu çiftlerini, leke ölçüsü sınır kuşağındaki 7×7 ortalamayı kullanır. Boş hücre o grupta örnek bulunmadığını gösterir.

## Karelerin tamamında doğrudan karşılaştırma

### Ortak diziler, R0 ortalaması, dB

| Dizi | Gerçek 1 | Düz iki kat | Ekstrapolasyon | Tek katsayı | 57’lik | Ham |
|---|---:|---:|---:|---:|---:|---:|
| S0 witcher3 | 36,29 | 29,11 | 34,85 | 33,47 | 34,51 | 38,80 |
| S0 satranc | 27,49 | 34,57 | 35,48 | 35,87 | 35,46 | 43,64 |
| S0 kar | 47,82 | 54,55 | 54,36 | 55,39 | 55,93 | 51,85 |
| S0 alien | 33,02 | 41,02 | 38,64 | 38,60 | 38,46 | 44,22 |
| S1 witcher3 | 37,41 | 39,66 | 42,08 | 41,26 | 41,96 | 44,69 |
| S1 satranc | 24,65 | 29,85 | 33,20 | 32,97 | 32,13 | 34,80 |
| S1 kar | 32,55 | 35,27 | 36,52 | 37,86 | 37,79 | 34,50 |
| S1 alien | 27,55 | 33,88 | 32,32 | 32,41 | 32,40 | 42,56 |
| Tümü | 33,35 | 37,24 | 38,43 | 38,48 | 38,58 | 41,88 |

Ham taşımanın beş yöntemi birden geçtiği dizi sayısı **6/8**.

### Ortak diziler, iki ayrı tohum, kod²

| Dizi | Gerçek 1 | Düz iki kat | Ekstrapolasyon | Tek katsayı | 57’lik | Ham |
|---|---:|---:|---:|---:|---:|---:|
| S0 witcher3 | 15,81 | 80,21 | 21,38 | 29,73 | 23,40 | 8,48 |
| S0 satranc | 105,79 | 21,99 | 14,43 | 13,12 | 14,53 | 5,21 |
| S0 kar | 1,18 | 0,45 | 0,41 | 0,38 | 0,37 | 0,34 |
| S0 alien | 36,08 | 6,27 | 10,59 | 10,93 | 11,17 | 2,21 |
| S1 witcher3 | 11,42 | 7,75 | 4,29 | 5,25 | 4,46 | 2,06 |
| S1 satranc | 236,83 | 68,50 | 35,72 | 37,87 | 44,86 | 26,85 |
| S1 kar | 38,46 | 21,42 | 15,48 | 12,47 | 12,59 | 22,60 |
| S1 alien | 113,04 | 27,62 | 38,08 | 37,53 | 37,35 | 7,63 |
| Tümü | 69,82 | 29,28 | 17,55 | 18,41 | 18,59 | 9,42 |

Ham taşımanın beş yöntemi birden geçtiği dizi sayısı **7/8**.

### Yerel diziler, R0 ortalaması, dB

| Dizi | Gerçek 1 | Düz iki kat | Ekstrapolasyon | Tek katsayı | 57’lik | Ham |
|---|---:|---:|---:|---:|---:|---:|
| Yerel 20 | 28,87 | 33,89 | 33,75 | 33,30 | 32,87 | 34,12 |
| Yerel 21 | 31,60 | 34,17 | 35,48 | 35,63 | 35,58 | 34,83 |
| Yerel 22 | 28,60 | 28,91 | 29,47 | 30,36 | 30,38 | 35,41 |
| Yerel 23 | 35,35 | 36,01 | 37,90 | 38,00 | 37,72 | 35,15 |
| Yerel 24 | 31,51 | 34,33 | 35,52 | 35,67 | 35,79 | 36,44 |
| Yerel 25 | 32,05 | 37,11 | 35,31 | 36,18 | 35,91 | 34,62 |
| Yerel 26 | 27,16 | 31,76 | 30,34 | 32,54 | 33,06 | 36,02 |
| Yerel 27 | 25,57 | 30,34 | 27,57 | 29,24 | 29,36 | 30,57 |
| Yerel 28 | 32,32 | 36,24 | 36,41 | 37,15 | 37,19 | 35,60 |
| Yerel 29 | 31,43 | 34,53 | 34,78 | 35,03 | 34,78 | 33,14 |
| Tümü | 30,45 | 33,73 | 33,65 | 34,31 | 34,26 | 34,59 |

Ham taşımanın beş yöntemi birden geçtiği dizi sayısı **5/10**.

### Yerel diziler, iki ayrı tohum, kod²

| Dizi | Gerçek 1 | Düz iki kat | Ekstrapolasyon | Tek katsayı | 57’lik | Ham |
|---|---:|---:|---:|---:|---:|---:|
| Yerel 20 | 106,58 | 39,46 | 38,95 | 44,78 | 48,63 | 26,68 |
| Yerel 21 | 30,18 | 28,44 | 14,70 | 14,37 | 13,70 | 25,74 |
| Yerel 22 | 100,00 | 104,64 | 92,57 | 77,71 | 77,57 | 17,31 |
| Yerel 23 | 18,02 | 16,77 | 8,44 | 9,24 | 9,15 | 16,13 |
| Yerel 24 | 48,31 | 28,71 | 22,31 | 21,53 | 20,95 | 14,90 |
| Yerel 25 | 43,11 | 17,48 | 22,22 | 19,84 | 20,65 | 21,95 |
| Yerel 26 | 117,88 | 51,41 | 65,78 | 39,24 | 36,53 | 18,72 |
| Yerel 27 | 173,14 | 56,74 | 106,60 | 73,49 | 71,66 | 72,24 |
| Yerel 28 | 33,10 | 18,14 | 14,67 | 12,57 | 12,79 | 17,80 |
| Yerel 29 | 44,68 | 27,76 | 22,14 | 21,02 | 22,17 | 29,65 |
| Tümü | 71,50 | 38,96 | 40,84 | 33,38 | 33,38 | 26,11 |

Ham taşımanın beş yöntemi birden geçtiği dizi sayısı **4/10**.

### Claude’un kayıtlı ölçümü

[70 satır](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/83959ac680bdce95a398d5eb0613af9cbefc3959/arastirma/claude-ogrenilmis-gecis/sonuclar/ham_birlestirme.json) yeniden toplandı. Bu tabloda yalnız yayımlanmış aynı üç yöntem var. World at War için bağımsız ölçüm yok.

| Kayıt | Gerçek 1 | Düz iki kat | Ham |
|---|---:|---:|---:|
| İlk 6 | 34,23 | 37,08 | 41,65 |
| Eşleşen 8 | 33,32 | 37,13 | 42,14 |
| Tüm 10 | 33,16 | 37,02 | 42,08 |

## Girdi, tür ve geçmiş

Girdi satırlarında ölçülen ikinci yuvanın girdisine g uygulanıyor. Tür satırlarında aynı ağ ölçümü ve piksel başına geçiş kimliği var. G eki, yeni pikselde ilgili ağ geçmişi yerine güncel ağ girdisinin verildiğini gösteriyor. 4 ve 8 piksel, olayın dışındaki yumuşatma genişliği. Tek ve çift sütunları yalnız olayın ilk anını kapsıyor. Renk aynı çekirdekteki R−G ve B−G ölçüsü. Titreme, son 1–6 karede olay yaşayan piksellerde hareketle hizalı yüksek frekanslı hata.

### Ortak dizilerde ekran ve renk

| Yöntem | Tümü | Olay | Tek | Çift | Renk | Titreme | Sonraki çift |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gerçek 1 | 69,82 | 68,51 | 69,57 | 67,15 | 17,68 | 1,36 | 82,08 |
| Düz iki kat | 29,28 | 58,78 | 59,08 | 58,40 | 17,58 | 2,23 | 106,68 |
| Ekstrapolasyon | 17,55 | 25,34 | 25,33 | 25,35 | 5,95 | 1,04 | 35,23 |
| Tek katsayı | 18,41 | 26,18 | 26,46 | 25,82 | 7,62 | 1,12 | 44,53 |
| 57’lik | 18,59 | 24,40 | 24,62 | 24,11 | 7,08 | 1,03 | 37,13 |
| Ham | 9,42 | 51,30 | 53,14 | 48,93 | 12,87 | 5,11 | 25,87 |
| Girdi sert | 11,01 | 62,46 | 66,92 | 56,71 | 16,87 | 5,25 | 41,60 |
| Tür sert | 9,16 | 41,63 | 43,41 | 39,35 | 9,34 | 5,15 | 50,53 |
| Girdi 4 | 17,90 | 79,38 | 80,41 | 78,05 | 20,62 | 5,14 | 64,46 |
| Tür 4 | 11,92 | 41,62 | 42,77 | 40,14 | 8,31 | 8,05 | 50,53 |
| Girdi 8 | 24,08 | 92,21 | 91,21 | 93,50 | 22,61 | 5,24 | 93,07 |
| Tür 8 | 14,48 | 45,81 | 51,30 | 38,75 | 8,47 | 9,93 | 50,53 |
| Ham + G | 18,33 | 100,89 | 102,16 | 99,26 | 18,16 | 6,35 | 75,18 |
| Girdi sert + G | 19,16 | 102,22 | 102,99 | 101,23 | 18,98 | 6,27 | 69,78 |
| Tür sert + G | 20,34 | 114,32 | 127,15 | 97,79 | 16,14 | 5,82 | 83,60 |
| Girdi 4 + G | 17,63 | 86,57 | 85,90 | 87,44 | 19,46 | 5,95 | 57,64 |
| Tür 4 + G | 18,80 | 87,98 | 81,30 | 96,57 | 11,97 | 6,81 | 83,60 |
| Girdi 8 + G | 18,18 | 82,91 | 80,68 | 85,79 | 20,10 | 5,97 | 53,20 |
| Tür 8 + G | 18,99 | 81,54 | 69,35 | 97,26 | 11,56 | 7,32 | 83,60 |

### Ortak dizilerde katkıların ayrımı

A ile B kendi gerçek ölçüm piksellerinde, ara pay ayrı hesaplandı. Son dört sütun olay çekirdeğinde. Taşınan sütunu sıranın normalde gerektirdiği katkıyı, eklenen sütunu o anda gerçekten eksik olan katkıyı kullanır. B yerine A ölçülürse iki hedef farklıdır.

| Yöntem | A | B | Ara pay | Ölçülen | Taşınan | Eklenen | Ekran |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ham | 3,19 | 3,32 | — | 10,72 | 60,99 | 60,99 | 51,30 |
| Girdi sert | 5,90 | 3,73 | — | 21,44 | 66,25 | 75,08 | 62,46 |
| Tür sert | 5,90 | 3,73 | — | 21,44 | 66,25 | 17,70 | 41,63 |
| Girdi 4 | 5,09 | 3,71 | 8,20 | 17,03 | 82,19 | 91,03 | 79,38 |
| Tür 4 | 5,09 | 3,71 | 8,20 | 17,03 | 82,19 | 19,98 | 41,62 |
| Girdi 8 | 4,88 | 2,91 | 10,20 | 15,88 | 94,31 | 103,14 | 92,21 |
| Tür 8 | 4,88 | 2,91 | 10,20 | 15,88 | 94,31 | 21,82 | 45,81 |
| Ham + G | 8,93 | 5,37 | — | 28,00 | 62,07 | 62,07 | 100,89 |
| Girdi sert + G | 13,94 | 5,55 | — | 50,05 | 65,49 | 55,61 | 102,22 |
| Tür sert + G | 13,94 | 5,55 | — | 50,05 | 65,49 | 29,38 | 114,32 |
| Girdi 4 + G | 11,72 | 3,42 | 8,70 | 38,01 | 70,70 | 60,82 | 86,57 |
| Tür 4 + G | 11,72 | 3,42 | 8,70 | 38,01 | 70,70 | 24,34 | 87,98 |
| Girdi 8 + G | 11,17 | 2,81 | 9,23 | 35,03 | 73,80 | 63,92 | 82,91 |
| Tür 8 + G | 11,17 | 2,81 | 9,23 | 35,03 | 73,80 | 22,97 | 81,54 |

### Ortak dizilerde sınır ve sonraki B

İlk dört sütun aynı konumların ağ çıkışı ve ekrandaki hataları. >25 sütunu 25 kod² üzerindeki sınır çiftlerinin yüzdesi. Son iki sütun yalnız iki kare sonra her genişlikte gerçek B ölçülebilen sabit ortak alt kümede.

| Yöntem | Ağ çizgisi | Ağ lekesi | Ekran çizgisi | Ekran lekesi | >25 (%) | Sonraki B | O ekran |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ham | 16,56 | 8,70 | 16,68 | 8,80 | 12,69 | 26,36 | 30,24 |
| Girdi sert | 37,69 | 5,61 | 23,12 | 11,07 | 15,25 | 22,31 | 31,00 |
| Tür sert | 37,69 | 5,61 | 36,45 | 7,58 | 19,09 | 22,31 | 31,00 |
| Girdi 4 | 4,06 | 8,04 | 18,14 | 24,51 | 13,18 | 21,50 | 27,38 |
| Tür 4 | 4,06 | 8,04 | 8,38 | 14,66 | 7,00 | 21,50 | 27,38 |
| Girdi 8 | 2,97 | 8,91 | 18,30 | 35,60 | 13,27 | 20,45 | 24,42 |
| Tür 8 | 2,97 | 8,91 | 8,51 | 22,73 | 7,22 | 20,45 | 24,42 |
| Ham + G | 27,35 | 22,22 | 27,45 | 22,28 | 18,48 | 37,76 | 66,50 |
| Girdi sert + G | 37,61 | 17,50 | 28,36 | 23,89 | 18,65 | 31,02 | 66,85 |
| Tür sert + G | 37,61 | 17,50 | 49,22 | 26,88 | 22,05 | 31,02 | 66,85 |
| Girdi 4 + G | 8,31 | 12,17 | 24,09 | 22,03 | 17,80 | 29,11 | 62,83 |
| Tür 4 + G | 8,31 | 12,17 | 20,41 | 23,39 | 14,85 | 29,11 | 62,83 |
| Girdi 8 + G | 8,62 | 10,43 | 25,57 | 22,57 | 18,50 | 25,58 | 54,06 |
| Tür 8 + G | 8,62 | 10,43 | 23,58 | 22,01 | 16,15 | 25,58 | 54,06 |

Sınırda 1300554 çift, sonraki gerçek B için 7681 piksel-kare var.

### Yerel dizilerde ekran ve renk

| Yöntem | Tümü | Olay | Tek | Çift | Renk | Titreme | Sonraki çift |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gerçek 1 | 71,50 | 125,89 | 127,03 | 124,26 | 147,06 | 5,40 | 115,46 |
| Düz iki kat | 38,96 | 130,65 | 121,69 | 143,45 | 136,45 | 7,07 | 52,05 |
| Ekstrapolasyon | 40,84 | 89,61 | 83,92 | 97,73 | 83,71 | 5,04 | 63,45 |
| Tek katsayı | 33,38 | 97,23 | 92,86 | 103,46 | 105,75 | 4,87 | 56,85 |
| 57’lik | 33,38 | 94,59 | 89,24 | 102,22 | 100,51 | 4,74 | 55,66 |
| Önceki t | 33,90 | 152,03 | 162,10 | 137,67 | 138,18 | 20,37 | 88,60 |
| Ham | 26,11 | 152,27 | 161,67 | 138,86 | 113,80 | 18,43 | 73,98 |
| Girdi sert | 30,60 | 175,68 | 191,67 | 152,88 | 144,92 | 18,77 | 56,40 |
| Tür sert | 28,66 | 140,79 | 132,31 | 152,88 | 149,18 | 15,45 | 62,92 |
| Girdi 4 | 30,23 | 168,08 | 178,96 | 152,55 | 145,84 | 18,27 | 48,78 |
| Tür 4 | 28,14 | 125,81 | 112,42 | 144,91 | 148,31 | 14,42 | 62,92 |
| Girdi 8 | 29,75 | 166,91 | 178,02 | 151,06 | 141,94 | 18,39 | 48,64 |
| Tür 8 | 27,57 | 119,59 | 109,70 | 133,70 | 141,60 | 14,19 | 62,92 |
| Ham + G | 42,73 | 316,82 | 291,36 | 353,13 | 253,21 | 24,33 | 82,48 |
| Girdi sert + G | 39,17 | 320,96 | 301,56 | 348,63 | 247,90 | 23,96 | 80,89 |
| Tür sert + G | 37,84 | 298,68 | 263,66 | 348,63 | 256,33 | 23,49 | 81,19 |
| Girdi 4 + G | 44,72 | 324,90 | 300,20 | 360,13 | 265,22 | 24,25 | 82,26 |
| Tür 4 + G | 43,43 | 302,48 | 268,02 | 351,64 | 293,38 | 24,05 | 81,19 |
| Girdi 8 + G | 45,19 | 323,46 | 296,58 | 361,81 | 263,25 | 24,21 | 81,72 |
| Tür 8 + G | 43,74 | 293,93 | 260,30 | 341,89 | 280,73 | 23,54 | 81,19 |

### Yerel dizilerde katkıların ayrımı

A ile B kendi gerçek ölçüm piksellerinde, ara pay ayrı hesaplandı. Son dört sütun olay çekirdeğinde. Taşınan sütunu sıranın normalde gerektirdiği katkıyı, eklenen sütunu o anda gerçekten eksik olan katkıyı kullanır. B yerine A ölçülürse iki hedef farklıdır.

| Yöntem | A | B | Ara pay | Ölçülen | Taşınan | Eklenen | Ekran |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ham | 3,72 | 23,12 | — | 101,12 | 243,28 | 243,28 | 152,27 |
| Girdi sert | 6,79 | 18,63 | — | 29,55 | 249,66 | 179,13 | 175,68 |
| Tür sert | 6,79 | 18,63 | — | 29,55 | 249,66 | 100,89 | 140,79 |
| Girdi 4 | 6,45 | 18,85 | 20,25 | 26,89 | 249,25 | 178,72 | 168,08 |
| Tür 4 | 6,45 | 18,85 | 20,25 | 26,89 | 249,25 | 94,25 | 125,81 |
| Girdi 8 | 6,72 | 18,48 | 19,07 | 28,94 | 248,58 | 178,05 | 166,91 |
| Tür 8 | 6,72 | 18,48 | 19,07 | 28,94 | 248,58 | 87,91 | 119,59 |
| Ham + G | 17,07 | 26,83 | — | 96,62 | 190,98 | 190,98 | 316,82 |
| Girdi sert + G | 26,31 | 21,14 | — | 143,46 | 188,38 | 127,10 | 320,96 |
| Tür sert + G | 26,31 | 21,14 | — | 143,46 | 188,38 | 87,86 | 298,68 |
| Girdi 4 + G | 26,70 | 26,27 | 28,03 | 146,50 | 193,29 | 132,01 | 324,90 |
| Tür 4 + G | 26,70 | 26,27 | 28,03 | 146,50 | 193,29 | 88,28 | 302,48 |
| Girdi 8 + G | 26,25 | 27,17 | 25,85 | 143,01 | 194,79 | 133,51 | 323,46 |
| Tür 8 + G | 26,25 | 27,17 | 25,85 | 143,01 | 194,79 | 85,88 | 293,93 |

### Yerel dizilerde sınır ve sonraki B

İlk dört sütun aynı konumların ağ çıkışı ve ekrandaki hataları. >25 sütunu 25 kod² üzerindeki sınır çiftlerinin yüzdesi. Son iki sütun yalnız iki kare sonra her genişlikte gerçek B ölçülebilen sabit ortak alt kümede.

| Yöntem | Ağ çizgisi | Ağ lekesi | Ekran çizgisi | Ekran lekesi | >25 (%) | Sonraki B | O ekran |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ham | 158,05 | 57,29 | 168,45 | 59,80 | 70,43 | 24,19 | 33,69 |
| Girdi sert | 71,34 | 22,99 | 188,68 | 66,20 | 71,94 | 20,08 | 27,86 |
| Tür sert | 71,34 | 22,99 | 116,56 | 51,21 | 55,41 | 20,08 | 27,86 |
| Girdi 4 | 18,19 | 21,68 | 170,03 | 61,08 | 70,47 | 21,29 | 26,98 |
| Tür 4 | 18,19 | 21,68 | 53,79 | 49,33 | 27,31 | 21,29 | 26,98 |
| Girdi 8 | 22,04 | 25,00 | 174,86 | 60,61 | 70,08 | 20,74 | 27,46 |
| Tür 8 | 22,04 | 25,00 | 57,42 | 53,21 | 25,93 | 20,74 | 27,46 |
| Ham + G | 259,34 | 105,53 | 265,31 | 106,17 | 73,79 | 27,56 | 48,25 |
| Girdi sert + G | 132,15 | 51,54 | 268,94 | 106,85 | 74,66 | 28,12 | 47,81 |
| Tür sert + G | 132,15 | 51,54 | 221,28 | 96,82 | 63,98 | 28,12 | 47,81 |
| Girdi 4 + G | 91,56 | 52,51 | 269,53 | 107,27 | 74,72 | 28,64 | 49,15 |
| Tür 4 + G | 91,56 | 52,51 | 190,24 | 104,81 | 48,45 | 28,64 | 49,15 |
| Girdi 8 + G | 83,67 | 51,63 | 255,75 | 109,00 | 73,63 | 33,17 | 55,55 |
| Tür 8 + G | 83,67 | 51,63 | 173,06 | 112,61 | 45,44 | 33,17 | 55,55 |

Sınırda 22760 çift, sonraki gerçek B için 92914 piksel-kare var.

## İz ve yüzeyin açılmasından sonraki ilk üç kare

İlk beş sütun yalnız ortak dizilerde geometrik olarak açığa çıkan arka planı kullanıyor. Yaşlar kademeli olarak daralan görünür yüzey kümeleri. Eski renk sütunu önceki nesneye yönelen ortalama işaretli fark, birimi kod. Eksen bu doğrultudaki çapraz hata. En sağdaki eşlenmiş iz yerel üç ayrı nesneli ve nesnesiz tekrardan geliyor.

| Yöntem | 1. kare | 2. kare | 3. kare | Eski renk | Eksen | Eşlenmiş iz |
|---|---:|---:|---:|---:|---:|---:|
| Gerçek 1 | 105,57 | 90,56 | 85,99 | -4,20 | 89,29 | 108,74 |
| Düz iki kat | 25,23 | 16,57 | 15,31 | 1,12 | 19,01 | 65,39 |
| Ekstrapolasyon | 22,05 | 15,01 | 15,07 | -1,04 | 16,38 | 68,77 |
| Tek katsayı | 20,41 | 16,14 | 15,73 | -0,60 | 15,32 | 69,49 |
| 57’lik | 18,02 | 14,09 | 13,93 | -0,42 | 12,83 | 70,98 |
| Ham | 287,79 | 25,33 | 18,03 | -10,26 | 268,90 | 114,19 |
| Girdi sert | 320,27 | 26,27 | 19,15 | -10,81 | 292,34 | 108,67 |
| Tür sert | 158,20 | 31,18 | 19,70 | -6,17 | 147,45 | 68,98 |
| Girdi 4 | 325,89 | 22,69 | 17,81 | -10,93 | 294,59 | 100,31 |
| Tür 4 | 114,08 | 35,00 | 19,25 | -5,09 | 108,02 | 59,25 |
| Girdi 8 | 323,18 | 21,86 | 17,79 | -10,76 | 289,11 | 109,81 |
| Tür 8 | 83,26 | 40,42 | 20,79 | -4,16 | 77,45 | 69,58 |
| Ham + G | 339,40 | 71,07 | 42,96 | -11,16 | 326,29 | 142,97 |
| Girdi sert + G | 349,81 | 61,66 | 41,34 | -11,62 | 335,24 | 142,90 |
| Tür sert + G | 226,91 | 69,69 | 42,52 | -7,29 | 216,21 | 115,12 |
| Girdi 4 + G | 357,53 | 58,75 | 40,46 | -11,73 | 341,79 | 134,29 |
| Tür 4 + G | 185,70 | 76,23 | 39,20 | -6,06 | 177,64 | 103,62 |
| Girdi 8 + G | 347,90 | 51,77 | 37,80 | -11,54 | 331,02 | 151,48 |
| Tür 8 + G | 148,57 | 81,11 | 36,03 | -5,05 | 139,76 | 113,21 |

Ortak, ilk üç yaşın piksel-kare sayıları sırasıyla 50972, 40789, 33623. Eşlenmiş yerel iz ölçümünde 57337 piksel-kare var.

[Ortak kareler](frames_shared.json) · [Yerel kareler](frames_local.json) · [Ortak dizi sonuçları](gate_shared.json) · [Yerel dizi sonuçları](gate_local.json) · [Yüzey](gate_reveal.json) · [Takip](gate_follow.json)
