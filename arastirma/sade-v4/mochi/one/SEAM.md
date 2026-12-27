# 1,00 · Dikiş ve hareketli kenar denetimi

[Small ile 1,00’da çalışan Chime](small-chime.json) hiç örtülmeyen duvarın dikişlerinde kaynak kenarına daha yakın çıktı. Hareketli şerit sınırında ise kaynak değişimini çıkardıktan sonra ölçülen RGB hareket enerjisi **20.232’den 68.441’e** yükseldi. Şeridin açtığı duvarda da kaynağa göre kenar farkı büyüdü.

[seam.py](seam.py) sekiz şeritli RGBA8 kareyi karşılaştırır. İki yöntem de aynı ağda ve tam 1,00 ayarında olmalıdır. Ayrıca [Small](null-small.json) ve [Silver](null-silver.json) için **V3’ün iki gerçek tekrarı arasında sıfır denetimi** yapıldı. İki tekrarda tüm kareler ve kenarlar birebir aynı çıktı. Silver için bu incelemede yalnızca sıfır denetimi var.

## Small ve Chime

[Birleşik kayıttaki](../evidence/real/small-1-v3-chime-event.json) V3 ve Chime görüntülerinin ikişer çekimi kendi içinde eşleşti. Aşağıdaki değerler iki ekseni tüm bileşenleri üzerinden birlikte sayar. Son iki sütun, kaynak kenarı ile işlenmiş kenar arasındaki RGB farkının RMS değeridir. Sınır koordinatı 16’nın katı olan tüm dikişlerin ortak farkı V3’te 0,620, Chime’da 0,600 koddu.

| Bölge | Komşu çifti | V3’te olan, Chime’da kaybolan | V3 farkı | Chime farkı |
|---|---:|---:|---:|---:|
| Yalnız 16 sınırı | 39.384 | 12 | 0,409 | 0,389 |
| 32 tekrar sınırı | 33.624 | 0 | 0,800 | 0,778 |
| İç alan | 1.200.280 | 2.924 | 0,359 | 0,363 |
| İlk kare, şerit sınırı | 606 | 0 | 4,598 | 5,238 |
| Sonraki kareler, şerit sınırı | 4.242 | 0 | 3,263 | 3,738 |
| Yeni açılan duvar | 29.239 | 181 | 0,236 | 0,545 |

**İlk kare.** İki ağ çağrısı yapılan sıfırlama karesinde Chime 102.400 pikselin 69.314’ünde V3’ten farklı çıktı. RGB farkı RMS 0,61791 kod, en yüksek tek kanal farkı 4 kod. V3’ün iç alandaki 816 kenarı bu ilk karede Chime’da tamamen kayboldu. Aynı alanda V3 düzken Chime’da oluşan 579 kenar var. Dikişlerde ilk karede yalnız bir kenar kayboldu.

**Hareketli ayrıntı.** İlk kareden sonra şeridin dış sınırındaki 4.242 komşulukta 3.848 RGB kenarı daha zayıf, 212’si daha güçlü. Toplam kenar RMS’si 143,196’dan 141,624’e düştü. Şeridin sabit renkli iç yüzeyinde V3’te düzken Chime’da ortaya çıkan 41.991 komşuluk var. Buradaki kenar RMS’si 0,322’den 0,588’e çıktı. Yeni açılan duvarda 15.686 kenar kaynak değerinden uzaklaştı, 1.531 kenar yaklaştı. RGB farklarının kareleri toplamındaki en büyük artış 11 kod² ile kare 2’de (46,284)–(47,284) çiftinde görüldü.

**Zaman.** Sınırı izleyen 4.242 adımda RGB hareket enerjisi 3.339 kez arttı, 698 kez azaldı. V3’te tamamen durağan 215 adımın 183’ü Chime’da en az bir bileşende bir kodu aştı. İlk geçişte RGB enerjisi 2.964’ten 10.906’ya çıktı. Karşıt renk enerjisi aynı adımda 4.250’den 2.856’ya indi, sonraki altı geçişte 14.019’dan 39.098’e çıktı. Bu kayıtlar şeritsiz eş içermiyor. Hareketli sınırdaki değişim, nesne arkasındaki kalıcı izin doğrudan ölçüsü sayılamaz.

## Kapsam

- Her 320 × 320 karede sağ ve alt komşu çiftleri ayrı sayılır. Eksen adı, fark alınan doğrultudur. Kenar vektörü ikinci piksel eksi ilk pikseldir. Hem RGB hem `(R−G, B−G)` için işaretli tamsayı hesabı yapılır.
- `boundary` ve `interior` yalnız tüm kayıt boyunca şeridin hiç örtemediği duvarda, iki uç da uygunken sayılır. İkinci ucun ilgili koordinatı 16’nın katıysa dikiştir. Dikişin `only16` kısmı 32’nin katlarını dışlar. Kalan `repeat32` kısmı kaynak dokunun tekrar sınırıdır. Bu iki alt grubu dikiş toplamına yeniden eklemeyin.
- `first` ağın iki çağrılı sıfırlama karesi 0, `later` kareler 1–7, `all` sekiz karenin toplamıdır. `frames` tablosunda iki yöntem arasında değişen piksel sayısı, en büyük kanal farkı, RGB ve karşıt renk RMS farkı bulunur.
- `contour` şeridin bir yanından öbürüne geçen komşulardır. Sabit renkteki şeridin içinde doğal ince ayrıntı yoktur. `flat` içeride üretilen değişimi gösterir. `reveal` iki ucu da bir önceki karede örtülmüş ve şimdiki karede açık olan ayrıntıdır. Bu alanlar şeritsiz eşin yerini tutmaz.
- `moving` hareketli sınırın uçlarını bir önceki kareye x−8, y ile taşır. Arkadaki desen değiştiğinden kaynağın kendi değişimi çıkarılır. Yöntem kenarı G, kaynak kenarı X olduğunda artık `(Gₜ−Xₜ)−(Gₜ₋₁−Xₜ₋₁)` olur. Enerji tüm bileşen karelerinin toplamıdır. `new_step` V3 artığı tamamen sabitken diğer artığın en az bir bileşeninde bir kodu aşan değişimi sayar. Bu ölçü sınırın değişimini inceler. Birinci adım t=1, sıfırlama karesinden ilk geçiştir.

`measurements.groups` anahtarı dönem, renk uzayı, eksen ve bölgeden oluşur. `source`, `v3`, `compared` kenar enerjileridir. `difference` iki çıkış kenarının fark enerjisi, `error` ve `v3_error` kaynak kenarından fark enerjileridir. `*_rms` her bölgedeki tüm bileşenlere bölündükten sonra karekök alınarak hesaplanır. `weaker`, `stronger`, `lost`, `added`, `reversed` V3’e göre zayıflayan, güçlenen, tamamen kaybolan, düz alanda oluşan ve yönü tersine dönen kenarlardır. Yön karşıtlığında skaler çarpım negatiftir. `new_reverse` kaynağa göre yeni ters yöndür. `new_source_flat` kaynakta ve V3’te var olup diğer çıktıda kaybolan kenarı sayar. `worst_loss` kaynak farkının kareler toplamındaki en yüksek artışın ilk uç koordinatını verir. Kaynak karşılaştırması bağımsız bir ayrıntı göstergesidir. Stil etkisinin doğruluğunu tek başına ölçmez.

## Tekrar kontrolünde görülen doku farkı

Aşağıdaki değerler sekiz karenin tamamında yatay komşuların RGB kenar RMS’idir. İlk iki satır birlikte 35.248 dikiş, iç alan 600.600 komşu çifti içerir.

| Alan | Kaynak | V3 Small | V3 Silver |
|---|---:|---:|---:|
| Yalnız 16 sınırı | 10,752 | 10,611 | 10,775 |
| 32 tekrar sınırı | 20,800 | 20,711 | 20,914 |
| İç alan | 1,941 | 1,954 | 1,963 |
| Hareketli şerit sınırı | 141,879 | 142,667 | 136,997 |
| Yeni açılan duvar | 1,413 | 1,431 | 1,455 |

Kaynakta dahi dikişlerin kenar gücü iç alandan yüksektir. Bu nedenle yöntem farkı aynı adreste incelenir. Sadece dikişteki büyük değerden görünür hata çıkarılamaz. Hareketli kenarın kaynağa göre düzeltilmiş değişim enerjisi yatay ve dikey toplamında V3 Small için 20.232, V3 Silver için 78.815 oldu. Ağlar ayrı ölçülmelidir.

## Doğrulama ve yeniden çalışma

[Altı küçük test](test_seam.py) maske sınırlarını, 16 ve 32 ayrımını, ters yönleri, hareket eşlemesini ve hatalı kimlik reddini sınar. Betik tüm girdi ve model özetlerini, aynı sürücü ve V3 çalıştırıcısını, 41 ortak dosyayı, iki SPIR-V dosyasını, ağırlığı, çağrı sayılarını, alfa değerlerini, değişmiş piksel sayısını ve tekrarlanan sekiz kareyi denetler. Ayrıca mevcut `matched.py` kaydındaki kare ve duvar RMS değerlerini yeniden hesaplar. V3 tekrarlarının birbiriyle eşliği aday karşılaştırmasından önce aranır. Mevcut sonucu yeniden yazmaz, içeriğin birebir eşleşmesini ister.

```sh
source /workspace/scratch/env.sh
cd /workspace/sade/arastirma/sade-v4/mochi/one
taskset -c 0 nice -n 18 python3 -B -m unittest -v test_seam
taskset -c 0 nice -n 18 python3 -B seam.py --model small --null --out null-small.json
taskset -c 0 nice -n 18 python3 -B seam.py --model silver --null --out null-silver.json
```

Chime için yalnız tamamlanmış ve bağımsız özeti bilinen birleşik rapor kullanılır. `RAPOR_SHA` aynı ağın V3 ve Chime için ikişer tekrarlı `matched.py` raporunun sabit SHA-256 değeridir. Eksik aday veya uyuşmayan kanıt hata verir.

```sh
RAPOR_SHA=7ca7f9bdfb7ab0e9b95338ff23b5e0e48b6d84eec4fc967a3075bf7bd4fcc572
taskset -c 0 nice -n 18 python3 -B seam.py --model small \
  --report ../evidence/real/small-1-v3-chime-event.json \
  --pin "$RAPOR_SHA" --out small-chime.json
```

Silver için ağ, rapor, özet ve çıktı birlikte değiştirilir. Bu işlem kayıtlı verileri okur, Vulkan veya ağ çalıştırmaz.

## Silver için Chime tekrarı

[Ölçümde](silver-chime.json) ilk karede 102.400 pikselin 63.580'inde V3'ten farklı en az bir kanal var. RGB RMS uzaklığı 0,7274 ve en yüksek fark altı kod. Bu fark tek değerlendirmeden ne kadar sapıldığını göstermiyor. Hareketli sınırın kaynak değişiminden arındırılmış RGB adım enerjisi 78.815'ten 173.513'e çıktı. 4.242 çiftin 3.168'inde daha yüksek, 996'sında düşük. Enerji oranı 2,20 kat. Sabit duvar RGB adımının RMS artışı ayrı ölçümde %68,13. Chime her iki modelde de kararlılık koşulunu kaçırdı.

```bash
r=../evidence/real/silver-1-v3-chime-event.json
taskset -c 0 nice -n 18 python3 -B seam.py --model silver --report "$r" --pin "$(sha256sum "$r" | cut -d' ' -f1)" --out silver-chime.json
```
