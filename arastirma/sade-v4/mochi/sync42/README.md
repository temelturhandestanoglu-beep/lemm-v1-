# Tek değişken olarak ağ sayacı

[Tek Akış deneyinde](../seed42/README.md) aynı kimliği iki yuvada kullanmak, geçmişin iç yerleşimini ve sayacı birlikte değiştiriyordu. Bu deney her model için Spar 3,00, Aralık 2,00 ve Tek Akış 1,00 üzerinde üç kolu ölçer. Güç başına altı blok vardır. Her kol şeritli ve şeritsiz ikizleri içerir. Üç kolda da ilk fiziksel karede iki sıfırlama, yedi normal karenin her birinde tek ağ çağrısı vardır.

| Kol | Özellik kimliği | Ön işlem sayacı |
|---|---|---|
| stock | Her yuvaya ayrı | 0, 0, 1, 1, 2, 2, 3, 3, 4 |
| physical | Her yuvaya ayrı | 0, 0, 1, 2, 3, 4, 5, 6, 7 |
| shared | Ortak | 0, 0, 1, 2, 3, 4, 5, 6, 7 |

[Yalnız deney başlatıcısında](route.hpp) ön işlem komutunun ilk 128 baytlık bloğunun yerel kopyasında 23 numaralı sözcük değiştirilebilir. Sıfırlama komutları aynen iletilir. Shader, model, gürültü alanı, geçirilmiş geçmiş ve V4 renk formülü korunur. Sıfırlamadaki gürültü alanı adresi ile sonraki karelerdeki sıfır adresi farklı anlam taşır. Bir beklenmedik boyut, kimlik, çağrı ya da sayaç tüm koşuyu geçersiz kılar.

**Ayrım**. İlk iki karede stock ve physical görüntüleri tam eşleşmelidir. Sonraki karelerde fark oluşursa aynı özellik kimlikleriyle yalnız sayaç müdahalesinin etkisini gösterir. physical ve shared arasında kalan fark, ortak kimliğin değiştirdiği diğer durumlardan gelebilir. Eşleşme yalnız ölçülen görüntü çıkışı ve sahne için yorumlanır.

[Koşu doğrulama](physical.py) her blokta yüklenen dosyaları, Wave32 ve eşzamanlama doğrulamasını, 77 veya 153 gönderimi, dokuz ağ çağrısını, yedi geçmiş tüketimini, açıkça geçen sayaçları ve piksel çıktılarını denetler. [Karşılaştırma](compare_clock.py) aday dışı denetim için aynı model ve güçte V3'ü ayrı okur. 1,00'da özgün ve paylaşımlı iki kol [ayrı FP16 kayıtlı başlatıcıyla](../seed42) eşleşmelidir. 2,00 ve 3,00'da bağımsız V4 ikizleri de gereklidir. Kontrol eksikse sonuç yayımlanmaz.

Önce iki bağımsız koşu ve doğrulama gerekir. Örnek komutlar mochi dizininden ve yalnız özel yazılımsal Vulkan ortamında çalışır.

```bash
python3 -B sync42/physical.py small a --execute
python3 -B sync42/physical.py small b --execute
python3 -B sync42/physical.py small verify
python3 -B sync42/compare_clock.py small 3
```

Silver ve diğer güçler bağımsız değerlendirilir. Bu çalışma ürün sürücüsüne veya V3'e müdahale etmez. Donanım performansı ve NVIDIA yakınlığı bu ölçümlerden çıkarılamaz.
