# 18. seri · Renk yönü için son sınırlamayı eğitime katmak

[Ön tanı](QUANTGUARD.md) referans sabitken P yönünde renk adımlarını sıfırladı. Ancak mevcut katsayılarla tam güvende Q etkisi 1,93268 kaldı. Gerekli alt sınır 1,94. Bu seride değişmeyen yasal aralıkta ortak kaydırmanın ve saklamanın ne kadar hareket çaldığı eğitim hesabının içinde ölçülecek. 3,00 dışındaki seviyeler değişmiyor.

## Daraltılmış renk uzayı

s = Q−X ve t = Q−2P+X için [32 terimli uzay](STYLEBOUND.md) seçildi. Yalnız s ve X’ten hesaplanan 10 vektör özgün RGB ve ortak parlaklık yönünde kullanılabilir. t’ye bağlı 12 vektörün sadece kanal ortalaması eklenebilir. Bu nedenle çıkıştaki iki kanalın farkı sınırlama öncesinde P’ye bağlı değil. [Karşılıklı komşular](AXISFIT.md) eğitimde çok küçük ortalama düşüş sağladı, üç stilde birlikte yarar göstermediği için burada yok.

Durgun merkez en küçük N3 kare hatasıyla yalnız üç stilin 96 eğitim bölgesinde çözülecek. Tüm hesaplarda N1 en çok 7,46, X en az 14,03 ve Q en az 1,94 kod. Kayıtta hem ortak bütçeyi hem [stil başına orantılı bütçeyi](STYLEBOUND.md) ayrı dene. Her iki yöntemde 7,46 ile başla. Ayrıca 7,38 iç hedefi dene. Yalnız kendi tüm koşullarını sağlayan daha sıkı hedefi seç. Katsayıları 1/8192 adımında sakla. Her denemede ham, renk izdüşümü sonrası, koruma payıyla, her iki biçimin FP16 ve FP16 ardından RGB8 çıktıları ölçülecek. Bütün ölçümlerde eşik geçilmeli. Kaçırılan sınırı iç hesapta açık kadar, ayrıca 0,002 güven payıyla sıkılaştır. 12 adımdan sonra sonuç yoksa bunu kaydet. Yeni koşul koyarak eskisini gizleme. İki yöntemin biri bile uygulanabilir çözüm vermezse yeni mimari tasarla.

## Dört karşılaştırma

| Ad | Eğitim sınırı | FP16 için ek pay |
|---|---|---|
| Flint | Birleşik | Yok |
| Slate | Birleşik | Var |
| Jasper | Her stilde orantılı | Yok |
| Chert | Her stilde orantılı | Var |

Her çiftte tek katsayı takımı kullanılır. Kullanım sırasında stil etiketi veya NVIDIA verisi yok. Renk yönü X ve Q ile belirlenir. Kısmi geçmişte [Mica](SUPPORT-PLAN.md) biçiminde karşı katkıyı onar. Düzeltilmiş çiftte yeni katsayılarla istenen çıkışın ortalamasını bul. Gerçek çiftin renk yönünü bu ortalamaya kaydır. Ortak hareket tepkisini ekleyerek [RGB kutusuna](PROJECTION.md) yansıt. Geçmişe herhangi bir düzeltme yazma.

FP16 payı olan iki hesapta en yakın k kodunun etrafında [k−7/16,k+7/16] aralığına ve daima özgün kutuya kırp. Tam yarım kodda üst hücreyi seç. Hiç etki olmayan düz görüntüde düzeltme üretmemek için işlem ağırlığı min(1, 16 × en büyük mutlak düzeltme kodu). Yuvarlama sınırındaki süreksizlik hem ham pariteyi hem titremeyi bozabilir. Başarı eşiği değişmeyecek. Kodlama son noktaya eklenir, V3 veya yedek bir görüntü yolu yok.

[Ayrı Fern sınavı](FERN-SCENE.md) ve sekizinci sayısal banka dondurulacak. Adaylar dalda sabitlendikten sonra bu sınavlar açılacak. Önceki sahneler aynen tekrarlanacak. Önceki görüntünün taşınmış RGB değerine doğrudan erişim, okuma bütçesi ve aynı renkli farklı yüzeylerdeki belirsizlik ayrıca incelenecek.
