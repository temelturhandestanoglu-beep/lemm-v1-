# Sade V4 3.00 · Koyu yüzey ve ani ışık

**Araştırma kararı**　V3 kullanımda kaldı. Düz ve dokulu koyu yüzeylerdeki fark azaldı. Ani ışık sonrası ilk karede de kazanım var. Kalan renk, titreme ve yanlış geçmiş sorunları nedeniyle hiçbir adayı ürün sürümüne almadım.

**Devam için seçimim weave.** Önceki hibrite göre düz koyu duvar farkı %58,0, dokulu koyu duvar farkı %14,9, ani ışık farkı %15,5 düştü. Sabit N3 karşılaştırmasında üç stilin hem geneli hem koyu bölümü daha iyi. Buna karşılık düz koyu duvardaki dalgalanma V3’ten sekiz koşulun tamamında daha yüksek. Koyu zemini tek başına ele aldığımda lean, ışığı tek başına ele aldığımda repair daha iyi sonuç veriyor. Bu ölçümler farklı adaylara ait.

## Koyu zeminde ne değişti?

Bir cisim duvarın önünden geçiyor. İkinci çalıştırmada aynı duvar hiç kapanmıyor. Cisim çekildikten sonra aynı pikselleri karşılaştırıyorum. Fark, eski görüntünün iziyle birlikte ton ve işleme farklarını da kapsıyor. Rakamlar 0–255 ölçeğinde kanal başına hatadır. Küçük değer daha iyi.

- **Düz koyu duvar**　V3 0,0965, eski hibrit 0,3475 ve lean 0,0931. Lean ortalama şiddette sekiz koşulun hiçbirinde V3’ü aşmadı. Hiç örtülmeyen kontrol bölgesinde beş küçük gerileme kaldı.
- **Dokulu koyu duvar**　İlk altı karede V3 0,8202, eski hibrit 0,7739 ve lean 0,6251. İlk üç kare farkında da dört koşulun tamamında V3’ten iyi. Aynı dört koşulun birinde dalgalanma, ikisinde iki kodu geçen alan V3’ten daha yüksek.
- **Koyu bölgenin rengi**　Lean, sabit Standard referansının koyu piksellerinde N3 hatasını 3,682’den 3,732’ye çıkardı. Bütün görüntüdeki iyileşmenin bir kısmı daha aydınlık bölgelerden geliyor.

## Işık değiştiğinde

Geniş bir alanda geçmiş kullanılamadığında V3 eksik katkıyı eldeki ölçümle tahmin ediyor. Eski hibritin ilave katkısı bazı durumlarda depolanmış eski değere tekrar bakıyordu. Repair, V3’ün onardığı değeri kullanıyor ve geniş bir alanda güven düştüğünde güncel katkıya daha fazla ağırlık veriyor.

İlk parlama testinde repair, eski hibritin ilk kare hatasını 3,334’ten 2,399’a indirdi. V3 2,953’tü. İkinci karede fark 1,279 olarak kaldı. Bu değer V3’te 1,247. Sekiz koşulun dördünde ikinci kare gerilemesi var.

Yeni testte hedef duvarı sabit tutup aydınlanma, kararma ve iki farklı zamanda sönen parlamayla o duvara geri döndüm. 24 koşulda ilk altı kare ortalaması V3 0,678, hibrit 0,749, repair 0,628. Repair, 24 koşulun üçünde V3’ün üzerinde kaldı. İlk test ve yeni test farklı sahneler kullanıyor.

## İzin geri geldiği kare

Beşinci indekste sönen parlama testinde, üç zemin ve iki ağın ortalamasında V3, hibrit ve weave üçüncü temiz karede boş duvarla birebir eşleşti. Agree 0,461, resolve 0,130 hata bıraktı. İki düzenleme de dördüncü karede sıfıra indi. Parlama bir kare sonra söndüğünde de iki düzenleme ikinci karede fazladan iz üretti. Bu yüzden iki ölçüm aynı yönü gösterdiğinde ek düzeltme yapan kuralı eledim.

Weave, yeni 24 ışık koşulunun altı karelik ortalamasında 0,633 verdi. İlk kare 3,213, ikinci kare 0,472 oldu. Koşullardan üçü V3’ün üzerinde kaldı. Dokulu koyu duvarda ortalama fark ilk karede 1,131’den altıncı karede 0,395’e indi. Buna karşın aynı dört durumda zamansal değişim V3’ten yüksek kaldı. Bir izin daha çabuk sönmesi, görüntünün daha sakin olacağını tek başına göstermiyor.

## Görüntü kazanımı ne kadar korundu?

[Referans kaydı](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack) aynı Witcher 3 sahnesinin 310.9.16 Small FP8 / RenoDX karşılaştırması. Dokuz JPEG’in dosya özetleri doğrulandı. Üç stil aynı sahneyi gösteriyor. Stil başına 32 bölgede 373.248 piksel kullanıldı. Bu bölgeler önceki araştırmada da kullanıldığı için yeni sahnelerde doğrulama gerekiyor.

N3, NVIDIA DLL’inin üç değerlendirmeli kaydı. N1 tek değerlendirmeli kayıt. 3.00 bir güç ayarı. Sade ilk hazırlık dışında her karede tek ağ çağrısı yapıyor. Sabit sonuçlar, JPEG’deki AMD geçişlerinden yola çıkan görüntü formülü hesabı. Bu karşılaştırmada canlı NVIDIA veya Mochi çıkarımı yapılmadı. Gerçek shader eki yalnızca uygun Sade yolunda ve nötr stil koşullarında etkin.

Üçüncü turda önce güncel pikselin çevresine ve renk farkına bakıp düz koyu zemini dokulu gölgeden ayırdım. Weave ve agree yerleşmiş durumda aynı formülü kullanıyor. Agree, önceki ölçüme ve diğer katkıya göre farklar aynı yöndeyse küçük olanı kullanıyor. Resolve açık yerlerde ikinci katkıya daha fazla ağırlık veriyor. Koyu yüzeyleri doğrudan kısmak Standard’da hibrit kazancının yalnız %55’ini korumuştu.

| N3 RMS | Standard | Natural | Cinematic |
|---|---:|---:|---:|
| V3 vekili | 5,113 | 4,218 | 3,402 |
| Önceki hibrit ve repair | 4,681 | 3,736 | 3,000 |
| Lean | 4,629 | 3,699 | 2,970 |
| Weave ve agree | 4,659 | 3,718 | 2,990 |
| Resolve | 4,609 | 3,695 | 2,957 |

Resolve, Standard’da N3 açısından hibritten daha iyi ortalama verdi. Aynı stilde 32 bölgenin 13’ü önceki hibritten, biri V3’ten daha kötü. Koyu bölge N3 hatası 3,682’den 3,675’e düştü. Koyu renk hatası ise 2,082’den 2,120’ye yükseldi. N1 hatası da 9,222’den 9,322’ye çıktı. Referansa yaklaşmayı tek bir benzerlik yüzdesiyle ifade etmek doğru olmaz.

## Uzun testte açık kalan sorunlar

Ayrı CPU deneyinde iki farklı renk işlemi ve iki farklı başlangıç sırasıyla dört adet 4.096 adımlık dizi kullandım. Kısa ışık dizileri ve zıt geçmiş çiftleriyle birlikte toplam 19.264 adım. Aynı girişleri farklı yöntemlerle tekrar işlemek sayıya eklenmedi. Bu hesap, V3’ün tam duvar onarımını içermiyor.

- Uzun dizide hareket sırasındaki zamansal hata V3 0,439, hibrit 0,441, agree 0,432. Hareket eden ışık şeridinde üç geçişli vekil hedefe göre V3 0,872, hibrit 0,861, agree 0,969. Harekette ışık süpürmesi ayrı bir sorun.
- Yanlış B okumasında, bir piksel dışarıya renk taşması kontrolü önemli. İki test ağında kontrollü hata verildiğinde V3 dış şeritte 0, eski hibrit ve repair 0,721, lean 0,904 RMS verdi. Bu sınama gerçek oyunda hatanın görülme sıklığını ölçmez.
- FPS, %1 düşük FPS ve girişten görüntüye gecikme için RX 9070 XT ölçümü yok. İki derleme ayarında görüntü okuma, yazma ve bariyer sayıları kendi V3 karşılıklarıyla aynı kaldı. Performans ayarlı SPIR-V’de sayılan aritmetik işlemler V3’te 10.754, eski hibritte 10.818, repair’de 10.828, lean’de 10.824, agree’de 10.873. Bunlar çalıştırılan GPU komutu veya süre ölçümü değildir.

## Kapsam ve doğrulama

[Birinci koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51996064282) · [İkinci koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51996563989) · [Üçüncü koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51997504608)

Gerçek RenoDX ana kodu ile geçici Sade shader’ları, 384 × 216 Lavapipe ve iki deterministik vekil ağ kullanıldı. Her tur ve ağ için 240 kontrollü hata, 1.056 kamera, 3.600 duvar ve ışık, 2.400 altı karelik izleme olmak üzere 7.296 kare işlendi. Toplam 43.776 işlenmiş kareye yöntemler, boş duvarlar ve tekrarlar dahil. Aynı sahne ve işlemler tekrarlanır. Kaynak hızı 30 olan sınama, kare üretimli 30 → 60 oyun testi sayılmaz.

Önceki turla 492 eşleşme ve bu üç tur arasında 472 eşleşme kontrol edildi. Ortak V3 ve hibrit ölçümlerinde fark yok. Dokuz yeni adayın dokuzu da en az bir koşulda geriledi. 1.00 ve 2.00 kilitleri sınanan örneklerde korundu. Ağ girdileri, çağrı sayısı ve sıfırlamalar denetlendi. V3’ün sekiz sabit dosyası değişmedi. 2.1.20, Test 2 ve Test 3 kurulumlarındaki ikişer Sade shader’ı aynı kayıtlı özetlerle eşleşti. V3’e, ana dala, etiketlere, gecikme ayarlarına veya kurulumlara yazılmadı.

Deney arşivinde isik/HOW.md yöntem ve tekrar komutlarını, isik/evidence dizini de ham Vulkan satırlarını ve sonuç tablolarını içerir. Adaylar yalnız araştırma dalındaki geçici kopyalara uygulanır.
