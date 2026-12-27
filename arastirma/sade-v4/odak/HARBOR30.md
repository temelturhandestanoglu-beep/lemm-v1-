# Hareketli kamera, fren ve dönüş · ilk bağımsız sınav

**Shuttle, sekiz koşulun tamamında iz, dalgalanma ve karşıt renk hatası ortalamalarını V3'ün altına indirdi. Yerel renk sıçraması ve taşma koşulunu geçemedi.** Gerçek ekran kartı, eğitimli ağ veya oyun üzerinden sonuç çıkarılamaz.

[Ön kayıt](HARBOR28.md) · [Geometri düzeltmesi](HARBOR28FIX.md) · [Seçim](SHUTTLE28.md) · [İlk kayıt](evidence/harbor28_record.json) · [Puanlar](evidence/harbor28_score.json) · [Ayrıntılı karşılaştırma](evidence/harbor28_review.json) · [Hareket evreleri](evidence/harborphase30.json)

3,00. 432×240, 28 kare, iki yazılımsal ağ, iki aydınlatma, 24 ve 48 Hz örnekleme. On karşılaştırma yöntemi ve ilk 44 koşulda seçilip sabitlenen tek aday. Olay ile örtücüsüz eş için 4.928 yazılımsal Vulkan karesi. Merkezler tam piksel kaymasıyla aynı dünya adresine taşındı. Toplam 125.412 açılma merkezinin her birinde altı yaş ve beş geçiş var. Sekiz koşul aynı sahne ailesinden. Veri bu sonuçtan sonra geliştirmeye açıldı.

## Ne kadar değişti?

| Yöntem | İz MAE | Dalga RMS | Renk RMS | Yeni renk adımı | Taşma işareti |
|---|---:|---:|---:|---:|---:|
| V3 | 0,79719 | 1,41993 | 1,40052 | 0 | 0 |
| Filament | 0,32939 | 1,10922 | 1,03302 | 6.099 | 2.746 |
| Rivet | 0,32935 | 1,10905 | 1,03292 | 6.066 | 2.743 |
| Tenon | 0,32778 | 1,10732 | 1,03165 | 6.047 | 2.737 |
| Shuttle | 0,32772 | 1,10695 | 1,03152 | 6.043 | 2.735 |

Merkez başına eşit ağırlıkla V3'e göre azalma %58,89, %22,04 ve %26,35. RMS hesaplarında kareler tüm merkezlerde birleştirildi. V3'te sıfır yeni adım ve taşma karşılaştırmanın tanımından gelir. Shuttle ile Tenon arasındaki dört olayın tamamı aynı merkezdeki kayıp sıçramalar, eklenen sıçrama yok. Dördü de çizgi üzerinde. Tenon'a göre kazanım küçük.

## Hangi anda bozuluyor?

Hareket, açılma anında bir kez atanmak yerine her aralığın kamera konumu farkından hesaplandı. İlk pozitif veya hızını koruyan pozitif fark ileri, küçülen pozitif fark fren, hareketin hemen ardından ilk sıfır duruş, diğer sıfırlar bekleme ve negatif fark ters yön. Ters yönde yavaşlama da son grupta. Bu tablo hareketin tek başına hataya neden olduğunu kanıtlamıyor.

| Evre | Geçiş | V3 rengi sabit | Shuttle sıçraması | V3 dalga RMS | Shuttle dalga RMS |
|---|---:|---:|---:|---:|---:|
| İleri | 63.960 | 22.024 | 1.156 | 1,6242 | 1,3590 |
| Fren | 75.416 | 18.756 | 2.025 | 1,4549 | 1,3174 |
| İlk duruş | 91.624 | 22.765 | 980 | 1,3805 | 1,1832 |
| Bekleme | 140.760 | 42.546 | 670 | 1,1014 | 0,4695 |
| Ters yön | 255.300 | 99.646 | 1.212 | 1,5209 | 1,1876 |

V3'ün R−G ve B−G değerleri aynı kaldığı halde Shuttle'da en az bir bileşen bir koddan fazla değişirse sıçrama sayıldı. 6.043 olayın 2.772'sinde Shuttle'ın örtücüsüz eşinde de bir kodu aşan adım var. Bunların 779'unda iki uçta da örtücülü ve temiz RGB birbirine eşit. Bütün olayları örtücü izine bağlamak hatalı olur. En büyük kesişim, fren sırasında aynı dünya merkezindeki giriş RGB'si değişmeyen koyu yüzeyde 1.837 olay. Komşu renkleri ve önceki aydınlatma bu sınıflandırmada sabit tutulmadı.

## En ağır kayıplar

- İkinci ağ, parlama, 48 Hz, 16. kare. Dünya (211,152), ekran (198,152), ikinci açık yaş. Pikselde adım hatası 216'dan 747 kod² değerine yükseldi.
- Aynı karede V3'e göre en fazla kötüleşen 5×5 yamanın merkezi dünya (209,154), ekran (196,154). Toplam 1.628'den 4.297'ye çıktı. Shuttle'ın kendi en yüksek yama hatası ayrı bir konumda 4.470, aynı yerde V3 4.144.
- İkinci ağ, parlama, 24 Hz, 8. kare. En büyük göreli kare kaybı 7.638 merkezde toplam 13.572'den 50.967'ye çıktı. Merkez başına artış 4,896 kod². Shuttle'ın en yüksek mutlak ortalaması ise 48 Hz'de 7. karede 18,846 kod². O karede V3 toplamı daha kötü.

## Doğrulama

İlk girdi ön kontrolünde C++ ile Python dili arasındaki negatif kalan farkı 24 Hz'de 40 adresi etkiledi. Çalıştırma öncesinde Python maskesi sabit C++ sahnesiyle eşlendi. Ölçü kuralları değişmedi. Kayıt ve ham izden iki puan hesaplaması eşleşti. Hesaplayıcı 6.043 adımı, iki yöntemin yaş başına hareket enerjisini ve sahne kimliklerini doğruladı.

```bash
source /workspace/scratch/env.sh
python3 -B -m unittest test_harbor28fix test_harborread29 test_harborphase30
python3 -B harborread29.py --record-sha 637c77db1361982db95ac1774121e738ed347bfde8712dc0b04f34a8160ac192 --score-sha 532a5caa9861817ecf7bdafa8eeb4ecd17c947b4b5e64d19d04f4e11c56e4b94 | cmp - evidence/harbor28_review.json
python3 -B harborphase30.py /workspace/scratch/harbor28a/run
```
