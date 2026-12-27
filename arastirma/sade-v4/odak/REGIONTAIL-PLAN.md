# Aynı sahnenin farklı bölgelerinde kazanımın korunması

22. seride kısa model 288 ayrılmış bölgenin N3 ortalamasını düşürdü ama 187 bölgede hata arttı. Geniş modelde N3 ortalaması da arttı. Sonraki adımda 288 bölgeyi kullanmayacağız. Önceki faz 0 eğitiminde üç stilin her birinden 32 adet 108 × 108 bölge var. İki hedefi her bölge için ayrı sayacağız. Herhangi bir aday veya doğrulama eşiği bu deneyle değişmeyecek.

## Çözüm

[Önceki eğim taramasının](BOUGHFIT.md) ilk 16 parlaklık terimi kullanılacak. Aynı terimlerde biri yalnız P−X, diğeri [iki eksen](FORKEDAXIS.md) kullanan iki renk yasası karşılaştırılacak. Altı veya on iki renk eğimi [0,1] aralığında. Eğitim aşamasında V3'ün N1 ve N3 bölgesel ortalama kare hataları sabit karşılaştırma değerleri. Çıktının bölge hatasından V3 hatasını çıkarıp V3 hatası artı bir kod kareye böleceğiz. Böylece parlak bir yamanın büyüklüğü sıralamayı tek başına belirlemez.

Tüm eğitim koşullarının en kötü karesel artığına, 192 bölge ve hedef çiftinin en kötü sekizde birinin ortalama göreli artığını ekleyeceğiz. Kuyruk ağırlığı sırasıyla 0, 0,25, 1, 4. Seçimde 24 kayıp için eşdeğer eşik formülü ve 0,0001 ölçekli yumuşak pozitif parça, raporda tam sıralama kullanılacak. İlk çözümde sıfır ek saklama payı. Sonraki her turda yedi işlem aşamasının en yüksek farkı uygulanacak. Izgara 1/8192 ve dört tur üst sınırı. Her denemenin son halinde 105 eğitim kontrolü, ham ve saklanan bölge kayıpları, en kötü bölge, kanal normu ve X, Q etki değerleri raporlanacak. Bu bir eğitim tanısıdır. Oyun davranışı veya genelleme iddiası yok.
