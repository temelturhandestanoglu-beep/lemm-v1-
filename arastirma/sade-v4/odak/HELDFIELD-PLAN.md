# Heldfield · 24. seri için ikinci bağımsız temiz çift deneyi

Ağırlıklar 0ed1ca5 durumunda sabit. Üretim öncesi kayıt. Deneyin amacı yeni dönüş ağırlığının, eğitimdeki sentetik yön ailesinden ve Prismfield dönüşümlerinden farklı işlemlerde gerçek üçüncü adımı ne ölçüde izlediğini ölçmek. Bu bir oyun, cihaz, NVIDIA veya hareket testi sayılmaz. Bu kayda bakılarak ağırlık, eğik açı, veri altkümesi veya eşik seçilmeyecek.

## Girdiler

Her aile için altı sabit parametre kümesi, her küme için üç bağımsız başlangıç görüntüsü, toplam 72 koşul. PCG64 dönüşüm tohumları 34021000, 50813000, 63127000 ve 77291000 tabanlarına i = 0…5 eklenerek elde edilir. Görüntü tohumu aynı tabana 100 + 8i + j eklenerek bulunur. j = 0, 1, 2 sırasıyla koyu yumuşak yüzey, orta tonda renkli doğrusal kenarlar ve açık tonda ince nokta dokusu. Işık ve doku eşleşmeleri sabittir, tek başlarına neden olarak yorumlanmayacak.

Her X görüntüsü 64 × 64 RGB ve [0,1] aralığında FP64. P = T(X), Q = T(P), R = T(Q). Parametreler üç adımda değişmez. Her adımda yerel terimler o anki görüntüden hesaplanır. Girdiye gürültü veya ara nicemleme eklenmez. Yalnız X, P ve Q kestirimde kullanılabilir. R ve yöntem kimlikleri değerlendirmeye ayrılır.

1. **ambient** çevresel eğimle uzamsal olarak değişen pozlama ve kanallara ayrı uygulanmış güç eğrisi.
2. **focus** yansımalı 3 × 3 binom bulanıklığı B ile yönü koruyan keskinleştirme. Her kanalda düzeltmenin işareti x−B(x) işaretidir.
3. **flare** eksen dışı radyal parlama, renkli ışık ve yerel parlaklık kontrastının birleşimi.
4. **bounce** birbirini besleyen üç kanalın geçirgenlik ve yansıma karışımı. Pozitif, satır toplamı bir olan çapraz matris ile kanalları farklı oranlarda karıştırır.

## Sabit yöntemler ve ölçüler

Q, V3, Shield, Aspen, Olive, Plum, fixed/0.25, turn/0.25, turn/1 ve guard.turn. İlk iki eski Orbit çözümü 105 eğitim koşulunu sağlar. turn/1, 22 ihlal ile olumsuz kontroldür. guard.turn son orbitguard dönüş ağırlığıdır. Önceden kaydedilen kaynak SHA-256 değerleri aşağıdadır.

- evidence/orbitfit.json `55bf9c41d6565b432c423ab5a0b7e33e9f1216f965a414ec730e3d7e8e648882`
- evidence/orbitguard.json `24320968d4b87184f276a9b655575d9abc7448468b8b514cb68b51bdf20a4aad`
- fieldscore.py `72064c24eb5ed8eea1614396894b8fd28e21f73899915a389279402eff5b3eb0`

fieldscore.show ile tam görüntüde geçmişsiz temiz çift ve mevcut yöntemlerin kutu kısıtları uygulanır. Yeni ağırlık aynı dönüş tabanı ve RGB korumasıyla kullanılır. fieldscore.centre ile içteki 56 × 56 alanda fieldscore.measure çağrılır. Sürekli kutu çıkışı, FP16 ve FP16 ardından RGB8 için Y, R ve Q aynı saklama işleminden geçer. Her yolda tüm koşullar, aileler ve başlangıç grupları için RGB RMS, mutlak hata ortalaması, parlaklık hatasının yatay ve dikey fark RMS değeri, en kötü koşul ve tek kanaldaki tepe raporlanır. Ortalamalarda koşullar eşit ağırlıklıdır, RMS için önce kareler ortalanır.

Yön ölçümü (Y−Q) ile (R−Q) arasındadır. Her iki vektör normu da 10⁻⁹ kodu geçiyorsa tanımlıdır. Negatif iç çarpım sayısı ve tanımlı sayısı, ortalama kosinüs, hedefin sıfır ve kestirimin etkin hedefte sıfır olduğu sayılar ayrı tutulur. Koşul başına V3 ve önceki geçerli dönüş çözümünden kötü sonuçların sayısı saklanır. Azalan ortalama tek başına onay gerekçesi oluşturmaz.
