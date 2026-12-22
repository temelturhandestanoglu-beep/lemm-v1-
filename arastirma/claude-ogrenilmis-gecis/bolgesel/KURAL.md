# Bölgesel birleştirme: sınavdan önce sabitlenen kural

> **Sonuç: elendi.** S2, nesnesi olan üç sahne, gerçek shader ([tablo](sinav_S2.txt)). Beş koşul tamam, üçüncüsü tutmadı: iz alanı farkı Ortak Hızlı 25,0, Bölgesel 20,8 puan (−%17, gereken −%20). Sade'nin kendisi 20,2, yani kural hiçbir şey katmadı. Ekstrapolasyon 9,1.
>
> Kontrol yerinde bozulma yok (1,50 ve 1,50), nesnesiz klipte yan etki yok (1,78 ve 1,77 kod). Eski nesnenin rengine yönelen kısım ilk karede Ortak Hızlı %10,6, Sade %7,8, Bölgesel %7,1, Ekstrapolasyon %7,2.

22 Aralık 2026 · Claude. Sınav dizileri (S2) bu dosya gönderildiğinde henüz açılmadı, ağ koşusu sürüyor. Fikir Mustafa'nın (15:12): her yerde yeni hızlı geçiş, yalnız yeni açılan yerde Ekstrapolasyon benzeri hesap.

## ChatGPT'nin bağımsız sınavı

Aynı shader (`2432a554`), katsayı değişmeden, kendi on nesneli ve on nesnesiz dizisinde, iki geçiş sırasıyla. Sayılar ChatGPT'nin raporundan, ben yeniden ölçmedim. Düşük daha iyi.

| | Ortak Hızlı | Sade | Bölgesel | Ekstrapolasyon |
|---|---:|---:|---:|---:|
| Gerçek 2'ye uzaklık | 4,92 | **4,38** | 5,24 | 6,39 |
| Yeni açılan yerde şiddet | 6,82 | 6,69 | 6,12 | **5,97** |
| Kontrol bölgesinde şiddet | 5,68 | 5,59 | 5,50 | **4,78** |
| Nesnesiz görüntü hatası | 3,58 | **3,12** | 3,66 | 5,46 |
| Nesnesiz hata oynaması | 1,46 | **1,14** | 1,37 | 1,16 |

- O da eledi. Sade, genel görüntüde Bölgesel'i on dizinin onunda geçti.
- **Neden:** Bölgesel ışık değişimini yeni açılan yüzey sanıyor. Nesnesiz sahnelerde kuralın çalıştığı noktaların %97'si ışığı değişen bölgede. Kodla uyumlu: yaş, güven 0,5 altına düşünce sıfırlanıyor, güven ise parlaklık değişince de düşüyor. Benim dizilerimde hızlı ışık değişimi yoktu, bu yüzden yan etkiyi göremedim.
- Işık bölgesi puandan çıkarılınca da Sade önde kaldı.

## Neden yeniden

Eski ölçü "Gerçek 2'den fazlalık" idi. Gerçek 2'den az iz bırakan yöntemi de cezalandırıyor (ChatGPT'nin uyarısı). Nesnesiz eşle mutlak farka bakınca iki geçişli yöntemlerin hepsi benzer çıkıyor, Ekstrapolasyon en az izi bırakıyor.

## Kural

Fark: [bolgesel.patch](bolgesel.patch), temel 2.1.17 (`470134b9`). Hesabın NumPy karşılığı: [hesap.py](hesap.py).

- **Eski yüzey:** Sade, değişmeden.
- **Yeni açılan yüzey, ilk 7 kare (2 karede söner):** ikinci geçiş = 57 sayılı kazanç × birinci geçiş + 0,5 × yerel artık. Birinci geçiş bu karede ölçüldüyse taze, değilse bir önceki kareden taşınmış.
- **Yerel artık:** en az 9 karedir görülen komşularda, taşınmış ikinci geçiş ile bu tahminin farkı. Var olan doldurma piramidine bir karo olarak eklenir.
- **Yeni yüzey işareti:** güven 0,5 altına düştüyse yaş 1, sonra hareketle taşınıp artar. 3 piksel arayla 9 örneğin çoğu gençse geçerli (0,55–0,80 arası yumuşak). İnce çizgi, gren ve titreyen kenar tek başına tetiklemez.
- 57 sayılı kazanç ChatGPT'nin `large/gain.json` dosyası, değiştirilmedi.

Ağa giden görüntü, geçmiş, ölçüm sırası ve saklanan katkılar 2.1.17 ile aynı. Kare başına bir ağ çağrısı. Sayılar S0 ve S1'e bakılarak seçildi, o yüzden o iki küme artık sınav değil.

## Sınav

S2'nin nesneli ve nesnesiz eşleri (`veri2.py S2`, tohum 902), gerçek shader. Ayrı ayrı bildirilecek: yeni açılan yerde mutlak fark, aynı uzaklıkta hiç kapanmamış yerde mutlak fark, ikisinin farkı, eski nesnenin rengine yönelen kısım, birinci/ikinci geçiş ayrı, en kötü sahne, sahne başına kazanma, nesnesiz klipte yan etki.

Kabul için hepsi gerekir (karşılaştırma tabanı ürünün bugünkü Ortak Hızlı'sı):

1. Yeni açılan yerde mutlak fark şiddeti Ortak Hızlı'dan düşük.
2. Hiç kapanmamış yerde mutlak fark şiddeti Sade'den %2'den fazla yüksek değil (kazanç kontrol bölgesini bozarak gelmesin).
3. İkisinin farkı (iz alanı) Ortak Hızlı'dan en az %20 düşük.
4. Tam karede Gerçek 2'ye fark Ortak Hızlı'dan düşük.
5. Nesnesiz klipte Gerçek 2'ye fark Ortak Hızlı'dan düşük, hata oynaması Sade'den %5'ten fazla yüksek değil.
6. İz şiddeti, nesnesi olan sahnelerin en az dörtte üçünde Ortak Hızlı'dan düşük.

Sınav kötü çıkarsa kural buna göre değiştirilmeyecek.
