# Renkli kenarda ölçülen tepkiyi iki parçaya ayırma · 3,00

Kamera sınavının sonuçları açılmadan tanımlandı. Bu deneyde yalnız daha önce açılmış 44 geliştirme koşulu kullanılır. [Sabit zemin tanısında](BRAKE28.md) iki renkli komşuya yakın koyu yüzeyde önemli kayıp var. [Shuttle](SHUTTLE28.md) parlak sırt aradığı için bu zeminlerde Tenon'la aynı sonucu veriyor. İzlemeli tekrarda 5×5 alanın tamamında ilk yaşta 0. yuva taze katkısı doğru, boşluk pozitif ve merkez düzeltmesi kapalı çıktı. İlk yaşta aşırı düzeltme, ikinci yaşta gerçek çifte dönme tek karelik bir sıçrama üretebilir.

## Koşul ve öngörü

Etkisizleşen bir rengi, bitmiş komşu pikselini veya V3'ü kullanma. Yalnız yeni açılan, yüksek karşıtlıklı renk sınırıyla kesişen merkez. Dört eksen komşusunda en az bir kanalda merkezin iki katını aşan bir değer ve en az bir kanalda merkezin altına inen bir değer olmalı. Aynı rengin düz devamı varsa ikinci yuvanın eksik ölçümünü kestirmek için oradaki ağ tepkisini ayır. Çevrenin tamamının geçerli sayılması aynı merkezde eksik ikinci katkının bulunmadığını kanıtlamaz. Yaş bilgisini ve merkez güvenini ayrıca denetle.

I merkezin güncel ağ girdisi, F ölçülen artım. X özgün merkez, Z öteki yuvanın hesaplanacak girdisi. Aynı yüzeyde merkez artımını yerel ton ve kenar bileşenlerine ayır. Yaş ve güven yeterliyse ilk yuvanın yanında önceki ikinciyi veya ikinci yuvanın yanında önceki birinciyi kullan. Aksi halde aşağıdaki üç kestirimi ayrı ayrı dene.

- **Tuck** yalnız geçmiş boşluğu sıfırsa yüksek karşıtlıklı sınırda iki giriş için de F ölçümünü kullan. Böylece bir kenar tepkisini, yerel ton örneği gibi aynı oranla ikinci kez büyütme.
- **Plait** aynı durumda, X ile özdeş renkte ve dört eksen komşusu da X olan en yakın eksen noktasının F₀ artımını bul. Bu noktanın gerçek girdisi J, ilk yuvada X, ikincide kendi birinci katkısı kullanılarak hesaplanan gösterim öncesi girdidir. v(z)=z(1−z)+1/255². G=F₀/v(J). Tahmin F+(Z−I)(1−Z−I)G. Bu formül I girişinde F değerini korur ve F−v(I)G kenar payını değiştirmez. |G| bir kanalda biri aşıyorsa veya destek yoksa yerel sabit artım hipotezini kullan. Çıkışa bulanıklık ekleme.
- **Twill** Plait hipotezini kısmi geçmiş boşluğunda da uygula. Tam boşlukta önceki gösterim kuralını koru. Işık ve farklı yüzeylere ait yanlış eşleşmelerde artan hataları ayrıca ölç.

Güvenilir önceki katkı koşulu 0. yuvada en az iki yaş, 1. yuvada en az bir yaş ve iki durumda da merkez güveni en az 0,999. Yalnız yeni ayrımın etkinleştiği yerde, merkezden alınan çift yeterliyse aramayı atla. Önceki parlak sırt ve düz bölge yolları saklanır. Yeni okuma yalnız önceden doldurulmuş grup belleğinden. Yalnız 3,00. Hız ölçümü ve aday seçimi bu deneye dahil değil.

## Kayıt

Her aday için bir kaynak ve iki derleme. İki levha grubunda aynı konumlarda yeni ve kaybolan renk adımlarını, basamak, tel ve çapraz deseni, ilk geçişi, en kötü kareyi, pikseli ve 5×5 bölgeyi ayrıca izle. Önceki üç geliştirme grubunda da kayıpları ayrı say. Bir adayın ortalama kazancı tek başına yeterli değil. Harbor'da önceden seçilen tek aday Shuttle olarak kalır.
