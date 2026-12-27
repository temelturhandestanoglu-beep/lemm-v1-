# Phaseveil | İki örtücüden sonra zemin açılması

Bu kayıt yalnızca girdiyi, maskeleri ve iz sırasını sabitler. Aday, ağ, shader veya Vulkan çalıştırılmadı. Bir başarı eşiği ya da yöntem sıralaması üretmez. Eski dört yerel sahnenin hiçbiri ve Returnlight kullanılmadı. Mevcut eşli ölçümün boyutları ve altı yaşlık karşılaştırma korunuyor.

## Düzen

Her koşulda 384×216 boyutunda 12 karelik olay ve aynı zeminin örtücüsüz eşi var. Bütün koordinatlar ve kareler sıfırdan başlar. Üç zemin kendi başına sabit kalır.

- `step` koyu gri, kademeli bir gradyandır. `3x+2y ≥ 705` çizgisinde 13 kodluk ek basamak var. `edge` grubunda 5×5 çevre çizginin iki tarafını da görür.
- `strand` kıvrımlı tek piksel telleri ters yönde uzanan üç piksel şeritlerle kesiştirir. Kesişimler, yalnız tel ve yalnız şeritten ayrı ölçülebilir.
- `inlay` birbirine dik, her satırda iki piksel genişliğinde sıcak ve soğuk diyagonal renk yollarından oluşur. Kesişimde üçüncü bir renk vardır.

Öndeki yatay levhanın ağzında eğik bir çentik, arkadaki dik levhada açık bir yarık vardır. İkisi de opaktır. Hareket eden desenler levhalara bağlıdır. Örtülmenin iki biti Python'da tutulur. Görünür ön yüz her zaman yakındaki levhadır. `counter` levhaları karşı yönlerde, kare başına (+23,+4) ve (−24,−3) piksel ilerletir. `brake` düşey ağırlıklı hareketi farklı anlarda başlatır ve durdurur. Uzak levha beşinci, yakın levha altıncı karede son konumuna gelir. Her iki yörüngede 6–11. karelerin konumları aynıdır.

Renk RGBA8, alfa 255, hareket RG16F ve derinlik R32F. Hareket, görünür yüzeyin önceki merkezi eksi şimdiki merkezidir. İlk karede ve zeminde sıfırdır. Yakın, uzak ve zemin derinlikleri sırasıyla 0,1875, 0,5 ve 0,875. Yeni açılmış zemin için de vektör sıfırdır. Önceki karede aynı adreste başka bir yüzey bulunabilir. Ölçüm koduna yüzey kimliği veya güven haritası aktarılmaz.

## Eşleme ve kapsam

Bir merkez son kez örtüldüğü karenin hemen ardından bir kez sayılır. Başlangıç karesi 1–6 aralığında olmalı ve merkez görüntü sınırından en az beş piksel içeride kalmalıdır. Başlangıçtan dizinin sonuna kadar 5×5 çevrenin tamamı açık kalır. Böylece olay ve eşin o çevredeki renk, hareket ve derinlik girdileri her ölçüm anında aynıdır. Sonradan yeniden örtülen bir yer için yalnız son açılış ölçülür. Sağda x ≥ 330 boyunca hiçbir levha görünmez.

| Yörünge, zemin başına | t=1 | 2 | 3 | 4 | 5 | 6 | Toplam | İkisi de üst üste gelmiş | Daha önce açılıp kapanmış |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| counter | 208 | 203 | 329 | 1.303 | 3.167 | 3.275 | 8.485 | 3.753 | 2.119 |
| brake | 937 | 950 | 520 | 611 | 798 | 721 | 4.537 | 987 | 159 |

Altı koşulda 39.066 merkez ve altı yaşta 234.396 eşli RGB gözlemi var. Zeminler adresleri paylaşır. `edge` için 453 ve 153, `crossing` için 51 ve 19, `joint` için 116 ve 51 merkez var. Küçük kesişim grupları toplu ortalamada kaybolabileceği için ayrı tutulur. Katı 5×5 koşulu görünür siluete çok yakın merkezleri eler. Test sabit zeminin açılma geçmişine duyarlıdır. Gerçek oyun, yanlış hareket vektörü, hareketli kamera veya bağımsız bir doğruluk hedefi içermez.

`coordinates(case)` satır önceliğiyle (x,y,t) verir. `groups(case)` aynı sırada mantıksal seçim dizileri verir. `near/far` önceki görünür levhayı, `prior_both` bir önceki karede iki katmanın üst üste olduğunu gösterir. `overlap` geçmişte herhangi bir örtüşmeyi, `switched` aynı adreste iki levhanın da ayrı zamanlarda görünmüş olmasını, `reopened` daha erken bir açılmayı gösterir. `odd/even` açılış karesinin paritesidir. Bu gruplar birbiriyle kesişebilir.

## CPU doğrulaması

Odak dizininde aşağıdaki iki komut kullanılabilir.

```bash
source /workspace/scratch/env.sh
taskset -c 3 python3 -B -m unittest -v test_phaseveil
taskset -c 3 python3 -B phaseveil.py --check
```

Altı birim testi ve C++ özsınaması geçti. CPU sürümü ayrı satır dolgularıyla üç düzlem üretir. Python her baytı, (x,y,t) dizilerini ve adres kodlu yapay izlerin sırasını karşılaştırır. Bağımsız ileri tarama 5×5 koşulunu sınar. Üretilen geçici ikili veri işlem sonunda silinir. `evidence/phaseveil_scene.json` kaynak, adres, maske ve giriş özetlerini tutar. `--record` var olan kaydı üzerine yazmaz. Bu çalışmada `--check --from-host /workspace/scratch/wall24/surface.cpp` ile eski geçici metindeki ölçüm bölümlerinin uyumu ayrıca doğrulandı.

## Sonraki bir Vulkan çalışmasına bağlantı

`phaseveil.harness()` depodaki `../isik/after.cpp` ve `../denge/reversal.inc` ölçüm yolunu kullanacak C++ metnini üretir. `phaseveil.harness((old/"surface.cpp").read_text())` aynı metni üretirken wallcapture geçici kaynağının eş kontrollerini, ölçülerini ve ad ayrıştırmasını da denetler. C++ metninin SHA-256 özeti `05987ec59ff8f2af8eef1c8fc8753029d48a5dbd06fb61066ee05357dfedd139`. Aşağıdaki komut yalnız yeni dizinde kaynak üretir.

```bash
tmp=$(mktemp -d /workspace/scratch/phaseveil-host.XXXXXX)
taskset -c 3 python3 -B phaseveil.py --emit "$tmp/surface.cpp"
```

Gelecekte geçici dizine aynı `lab.inc`, `stage.inc`, `fast217_fixture.inc`, `reversal.inc` konabilir. Derleme için wallcapture düzeni ve `-DSADE_LIGHT_AGES` kullanılabilir. Bu turda yalnız CPU sürümü derlendi. Tam sürümün çağrı biçimi `surface ağ.spv ilk_yöntem [diğer_yöntemler ...] yeni_iz.bin`. Her klasörün etiketi benzersiz olmalı. İlk yöntem diğerleriyle karşılaştırma içindir. Tüm yöntemlerde eş giriş denetimi açık, kuvvet 3,00, derinlik kılavuzu açık ve eski yapay cevabı değiştiren düzenek kapalıdır. Ağ ve yöntem başına 144 kare ile 1.406.376 bayt beklenir. Eski dört sahnenin sabit sayıları veya iz karmaları bu dosyaya uygulanmaz.

`phaseveil.blocks(path, methods)` yollanan yöntem sırasıyla her koşul için `(koşul, uint8[yöntem, olay/eş, yaş, merkez, RGB])` döndürür. Koşul sırası `CASES` içindedir. Adres dizisiyle yaş ekseni birlikte kullanılmalıdır. Örneğin `x,y,t = coordinates(case)[j]` için yaş `u` örneği `t+u` karesidir. Olay ve eş farkı alınmadan önce en az int16'ya geçilmelidir. Ölçüm çıktısında `AROW`, `AAGE` ve `RROW` alanları korunur. Bu turdaki adres kodları yalnız sıralama sınamasıdır.
