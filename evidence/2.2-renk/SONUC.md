# Kask dışındaki duvarın ton farkı

Aşağıda 16 pikselde bir oluşan sınırdaki ek sıçrama ve 2.1.17’ye göre tüm duvar örneklerinin ortalama mutlak farkı, 0–255 ölçeğinde yer alıyor. Her iki ölçüm ayrı değerlendirilmelidir. Yöntem ve sınırlar [KASK.md](KASK.md) dosyasındadır.

## Dokulu duvar

| Biçim | Güç | 2.1.17 ek | Eski 2.2 ek | 2.2.1 ek | Yeni 2.2 ek | Yeni 2.2’nin 2.1.17’den ortalama farkı |
|---|---:|---:|---:|---:|---:|---:|
| SDR | 2,00 | -0,001269 | -0,002704 | 0,429084 | -0,001908 | 0,267237 |
| SDR | 3,00 | 0,003280 | 0,006994 | 0,445045 | 0,007878 | 0,341257 |
| FP16 | 2,00 | -0,001050 | -0,001274 | 0,483139 | -0,001267 | 0,193777 |
| FP16 | 3,00 | -0,000180 | 0,000119 | 0,317920 | -0,000137 | 0,227213 |

## Düz duvar

| Biçim | Güç | 2.1.17 ek | Eski 2.2 ek | 2.2.1 ek | Yeni 2.2 ek | Yeni 2.2’nin 2.1.17’den ortalama farkı |
|---|---:|---:|---:|---:|---:|---:|
| SDR | 2,00 | 0,000359 | 0,000393 | 0,000000 | -0,000010 | 0,320947 |
| SDR | 3,00 | -0,001101 | 0,000526 | 0,000000 | -0,000034 | 0,382866 |
| FP16 | 2,00 | -0,000153 | 0,000371 | 0,000000 | -0,000158 | 0,158862 |
| FP16 | 3,00 | -0,000129 | 0,000219 | 0,000000 | -0,000073 | 0,190898 |

Düz ve dokulu yüzeylerin ölçümleri ayrı tutuldu. 2.2.1’de ek sıçramanın baştan çok küçük çıktığı koşullarda oran vermek yanıltıcı olur. Bu sonuçlar yalnızca sentetik sahne içindir.

## Kontroller

Dört sürümde 64 Vulkan çalıştırması tamamlandı. Sekiz gölgelendirici tekrar derlendi ve testte kullanılan dosyalarla bayt bayt eşleşti. Gerçek geçiş çıktıları her koşulda dört sürümde de aynıydı. [Ham sonuçlar ve dosya özetleri](results.json)

Burada yalnızca 16 piksel aralıklı sınırdaki fazladan sıçramayı ölçüyoruz. [Kask ve duvarın diğer bölgelerindeki renk farkları](KENAR.md) ve [hareketli renk kartı](KART.md) ayrı değerlendirildi.
