# İki eksen renk adımını neden büyütebiliyor?

**İki eksenli Plum ve Quince, P değiştiğinde 5.515 yeni renk olayı üretti. Q değiştiğinde olay sayısı 153’e, ters harekette 86’ya indi.** Tek eksenli Olive ve Cherry aynı sırada 377, 211 ve 201 olay üretti. Aynı ölçümde önceki Hazel için 441, 186 ve 228, Aspen için 460, 249 ve 293 olay vardı. Bir yöndeki kazanım öteki yönün kaybını karşılamıyor.

[Ölçüm](orchardjac.py) · [Denetim](test_orchardjac.py) · [Her hareket ve tepe örnekleri](evidence/orchardjac.json) · [Önceki ölçüm](BOUGHJAC.md)

Sabit X, tam geçmiş güveni, sıfır değişim işareti, güç 3,00. Aynı fazda k etkisiz olduğu için çiftler eşit. CPU’da P veya Q tek bir kanalda ±1 kod değişti. Ters yönde P ile Q aynı kanalda zıt yönlerde bir kod hareket etti. 32.768 merkezin altı hareketi içinde V3 iki renk farkını da sabit tuttuğunda bir kodu aşan R−G veya B−G değişimleri sayıldı. Sütunlar aynı örneklerin farklı aşamaları, kümülatif değiller.

| Giriş | Renk | V3 sabit | Ham | Kutu | FP16 | RGB8 | Tek kanal aşmadan |
|---|---|---:|---:|---:|---:|---:|---:|
| P | Tek | 162.196 | 0 | 0 | 0 | 377 | 377 |
| P | İki | 162.196 | 0 | 0 | 0 | 5.515 | 5.515 |
| Q | Tek | 2.424 | 0 | 2 | 791 | 211 | 64 |
| Q | İki | 2.424 | 0 | 74 | 104 | 153 | 25 |
| Ters | Tek | 2.695 | 0 | 1 | 8 | 201 | 77 |
| Ters | İki | 2.695 | 0 | 69 | 85 | 86 | 7 |

## Sürekli sınırın kapsamı

Kanal başına z = Q + F(P−X) − K(P+Q−2X). F ve K eğrilerinin bütün eğimleri [0,1] içindedir. Tek eksende K sıfır. Bir kodluk aralıkta, birden çok parçadan geçilse bile artış o parçaların uzunluklarıyla ağırlıklı ortalama eğimdir. Bu ortalamalara u ve v diyelim.

- P artınca yalnız o kanalda u−v ∈ [−1,1].
- Q artınca o kanalda 1−v ∈ [0,1].
- P artıp Q azalınca o kanalda u−1 ∈ [−1,0].

Ortak parlaklık gerçek sayılarda iki kanalı çıkarınca yok olur. Ancak ortak kayma iki kanalın yuvarlama eşiğine uzaklığını değiştirir. Biri yukarı, öteki aşağı kayarsa renk farkı iki adım oynar. P bulgusunun tamamı bu biçimdedir. İki modelin ortak parlaklık katsayıları da farklı olduğundan 5.515 olayı yalnız K eğrisine yükleyemeyiz.

## Tamsayı hedefin bedeli

Kutusuz tanıda önce z ayrı ayrı yuvarlandı, sonra hedefle arasındaki ortalama fark en yakın tamsayıya yuvarlanıp üç kanala eklendi. Eşitlikte üst tamsayı. Çeyrek kodluk girdi bankasında ve 1/8192 katsayı ızgarasında z tam 1/32768 kod ızgarasında. Bu kuralla tek hareket eden tamsayı en çok bir değişir. Ortak tamsayı renk farkında yine yok olur. Böylece üç harekette yeni renk olayı kalmadı. Aşağıda V3’ün **üç RGB kanalını da** sabit tuttuğu daha dar kümede tek kanalda bir kodu aşan olaylar var.

| Giriş | Renk | Sabit | Gerçek RGB8 | Kutusuz ortak | Giden | Gelen | Ortak tepe |
|---|---|---:|---:|---:|---:|---:|---:|
| P | Tek | 162.170 | 0 | 86 | 0 | 86 | 2 |
| P | İki | 162.170 | 0 | 127 | 0 | 127 | 2 |
| Q | Tek | 2.302 | 238 | 216 | 188 | 166 | 2 |
| Q | İki | 2.302 | 234 | 259 | 187 | 212 | 2 |
| Ters | Tek | 2.424 | 258 | 325 | 173 | 240 | 2 |
| Ters | İki | 2.424 | 255 | 358 | 183 | 286 | 3 |

Bu alternatif gerçek kutuya sığmayı garanti etmez ve adaya eklenmedi. Renk adımlarını yok ederken yeni RGB hatası üretti. [Önceki erişim deneyi](SHIFTREACH.md) kutu kısıtını ayrıca ele alır.
