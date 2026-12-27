# 21. seri · Glade

3,00 ön kaydı. [Prism](PRISM-SCENE.md) dört eş akışıyla 3f50b0b sürümünde önceden sabitlendi. Bu seri için seçimi yalnız [96 eğitim bölgesine](evidence/gladepair.json) ve önceki yöntemlerin teşhisine dayandırıyoruz. Prism, ayrılmış JPEG bölgeleri ve hareket sınavları bu seçimden sonra çalışacak. Geçiş eşikleri aynı.

## İki katkının renk farkı

X giriş, P ilk geçiş ve Q ikinci geçiş. a = P−X, b = Q−P. C(z) kanal ortalamasını çıkarır. s = C(a)+C(b), t = C(b)−C(a). Renk yönü s ve t üzerinden öğrenilir. İki geçişin küçük olanının en yüksek mutlak kanal değişimi üç kodun altındaysa renk terimi sıfır, parlaklık hesabı çalışır. Bu kural zayıf sayısal değişimleri büyütme riskini azaltmayı hedefler. RGB’nin kendisine veya doygunluğuna bir azaltma çarpanı uygulanmaz. Kareler arasında ilave örnekleme yok.

- G = 1 − 3 / maks(3, min(‖a‖∞, ‖b‖∞)). Bu paragrafta RGB birimi 8 bit kod.
- Z = ‖s‖² / (‖s‖² + ‖t‖² + 12). W = (‖a‖² − ‖b‖²) / (‖a‖² + ‖b‖² + 12).
- Joint, Gs, Gt, GZs, GZt üzerinde dört katsayı öğrenir. Balance ayrıca GWs ve GWt kullanır. Parlaklık için Grove’daki 16 terimin katsayıları her seferinde renk ile birlikte öğrenilir. Sınırları koruyan son işlem aynı kalır.

## Eğitimde başarısız ve başarılı denemeler

[Gladefit](evidence/gladefit.json) önceki [Wedge](WEDGEFIT.md) deneyini, ortak parlaklığı en dar kanalın alt ve üst sınıra uzaklığına göre değiştirerek tekrarladı. Renk yönü hem Q hem net değişim ile zıt renk düzleminde negatif iç çarpımdan kaçınır. Altı parlaklık kuralı, iki renk eğrisi ve üç N1 bütçesinin 36 birleşiminden 20’si yedi aşamanın sınırlarını sağladı. En düşük sürekli N3 hatası 4,05010, saklama sonrası 4,05872. Bu yüzden elendi. [Forkfit](FORKFIT.md) ayrıca dört farklı zengin sözlüğü 7,38 bütçesinde denedi.

[Gladepair](gladepair.py) renk yönünü iki katkı üzerinden serbestçe öğrenir. 5 aile ve 3 bütçenin tamamı yedi eğitim denetimini geçti. Her aşamada N1 için belirtilen üst sınır, X için 14,03 ve Q için 1,94 alt sınırları korundu. Kısıtlar havuzlanmış eğitim RMS değerlerine aittir. Yalnız faz 0, üç stil, toplam 1.119.744 merkez. [Tüm ara sonuçlar](evidence/gladepair.json) başarısız sıkılaştırmaları da kapsar.

| Yöntem | N1 sınırı | Sürekli N3 | Saklanan N3 | Q = N3 iken renk normu düşen, sürekli / saklanan |
|---|---:|---:|---:|---:|
| Net | 7,46 | 3,80743 | 3,81628 | 17.561 / 6.585 |
| Joint | 7,46 | 3,82370 | 3,83241 | 2.558 / 1.446 |
| Split | 7,46 | 3,81173 | 3,82020 | 2.444 / 2.143 |
| Shape | 7,46 | 3,81357 | 3,82222 | 2.460 / 2.139 |
| Balance | 7,43 | 3,86819 | 3,87673 | 2.578 / 1.617 |

Net daha düşük ortalama hataya karşın önceden doğru 76.719 merkezde büyük kayıp getiriyor. Joint az terimle saklanan renk kaybını en çok azaltıyor. Balance daha sıkı 7,43 bütçesinde her iki katkının gücünü ayrı kullanarak Joint’in N3 hatasını azaltıyor. Bunlar eğitim tercihleridir. Örneğin renk normu artsa da ton hatası doğabilir. Kalan kayıplar geçişte bağışlanmayacak. Katsayılar 1/8192 adımlı. [Doğrudan yeniden hesap](gladetrain.py) yedi aşamada eğitimin bildirdiği RMS ile en fazla 1,78 × 10⁻¹⁵ kod ayrıldı.

## Eş adaylar

Ash ve Birch için Joint 7,46, Beech ve Maple için Balance 7,43. [Seçim ve dosya özeti](gladeplan.py) sabit. Her çiftte yalnız ikinci üye ilk kare kanıtını kullanır. [Önceki tanı](ONSETTRACE.md) iki katkının güçleri duvarda benzerken ani ışıkta ikinci katkının zayıflayabildiğini gösterdi. Dağılımlar örtüşüyor.

F = ‖f‖² güncel katkının, R = ‖r‖² diğer katkının gücü. c ve d önceki slot bazlı hata modelinden gelir. b eksik güven, n yeni yüzey göstergesidir. Geçmiş kullanılabilirken k sıfır. Aksi halde k = kırp(n,0,1) (1−b) maks(F−2R−c,0) / (F+R+c+dF). Diğer katkının enerjisi yarıyı aşıyorsa ek düzeltme yok. c gürültü payı ve d ölçek belirsizliğidir. 0 ≤ k ≤ 1−b. Olağan onarım adımı k oranında f−r yönüne taşınır. Renk aktarım payı b+k. Geçersiz geçmişin RGB’si kullanılmaz. Ash ve Beech hep k=0 alır. Aynı girişte yaş sıfırsa, güven sıfırsa veya geçmiş geçerliyse çiftlerin aynı olması gerekir.

Bütün adaylar yalnız deneysel. 2,00 ve 1,00 araştırmasına, sürüme veya V3’ü değiştirmeye onay vermez.
