# Ön kayıt 6: Sade, eski sınırların yankısı ve tarak çizgileri (23 Aralık 2026, 08:36)

Sonuçlar görülmeden yazıldı. Yalnız girdi resimlerine, sahneler bozuk mu diye bakıldı.

**Neden:** 06:29 paketinde (`54c89277`, aşağıda "önceki paket") önceki ölçünün görmediği iki kusur bulundu.

1. *Eski sınırların yankısı.* Önceki ölçü yalnız bir kare önceki siluetin sınırına bakıyordu. İki ve üç kare önceki sınırlara da bakılınca (`eskicizgi.py`) düz duvarda Sade 0,82 / 0,91 / 0,82, Gerçek 2 0,92 / 0,50 / 0,38 çıktı: Sade'de eski sınırlar sönmüyordu.
2. *Tarak.* Hızlı ince sütunların arkasındaki dar, koyu yerde bir piksellik dikey çizgiler vardı (komşu sütunlar arasında 7–14 kod). Kendi kuralımın seyrek örneklemesinden geliyordu.

**Ne değişti:** Yeni açılan yerde iki geçişin payı, her güçte, çevredeki oturmuş aynı renkli duvardan okunuyor; ayrıntı bu karenin kendi ölçümünden kalıyor. Örnekler ekranda sabit duran ızgaradan, sıfıra inen yumuşak pencereyle alınıyor. Küçük farkta ağın sözü de sayılıyor. Ağın girdisi, geçmişi ve iki geçişin saklanan payları aynı. **2,00'ın görüntüsü de değişti, yalnız yeni açılan yerlerde.**

**Kural:** `kural6.patch` (taban `54c89277`), `il.comp` SHA-256 `a8a65ead5568df2310a939f25617c2268e75c31a9cc786dcc64f8aefe5b4c31e`, derlenmiş `renodx_il_sade.spv` `954829dc20b46d13fe5d5664bc77c7aed476f651245513d91b661b6d4d34dff2`.

**08:43 düzeltmesi, puanlamadan önce:** ilk yazılan kural (`f337a67e…`) ürünün kendi sınamasında kaldı: çok hızlı dönüşte figürün duvarda bıraktığı en büyük iz 3 koddu, sınır 2. Dördüncü, daha geniş bir ızgara eklendi (2 kod). Hesabı değiştirmeyen iki düzenleme daha yapıldı: dizi yerine tek vektör, derinlik yoksa derinlik resmi okunmuyor. Bu sırada altıncı sınavın hiçbir çıktısı açılmadı; ağ kaydı kuraldan bağımsızdır. Üçüncü sınavda kask arkası ton 1,081, açık duvar 0,509.

**Ayarlandığı sahneler:** ikinci, üçüncü, dördüncü ve beşinci sınavın sahneleri. Ayar sırasında üçüncü sınavın üç zorunlu ölçüsü: 3,00 ortalama kenar izi 2,670 (sınır 2,836), açık duvar 0,501 (1,000), kask arkası ton 1,286 (1,351).

**Bilinen kayıp:** kask arkası ton ölçüsü Gerçek 2'ye göre fark. Gerçek 2'nin kendisi orada koyu bir gölge bırakıyor (şerit çevresinden 2–3 kod koyu); gölgeyi ondan çok silen bir kural bu ölçüde kötü görünür. İkinci sınavın `kask-donus` ve dördüncünün `kask-tugla` sahnesinde ilk Sade'yi bu yüzden geçiyor. Ölçü değiştirilmedi.

**Sınav:** `sinav6_veri.py` (SHA-256 `c95d72bebb9968a8e271288d1be84ee0a13d11287bbfe284b310c920cdcbbce1`), 10 yeni sahne × 10 kare: `kask-gri`, `kask-lamba`, `acik-duvar3`, `uc-direk`, `kapi-ac`, `silah-hizli`, `zipla`, `kovalama`, `cakma`, `uzak`. Mochi'nin gerçek büyük ağı, 640×384, yazılımsal Vulkan. Oyun ve RX 9070 XT değil.

**Tek puanlama:** `skor.py i w8x,p22,s0`, sonra:

- `sinav4_olc.py i w8x s0`: dördüncü sınavın bütün sınırları, aynen (3,00 ortalama kenar izi ≤ Gerçek 2; `acik-duvar3` ≤ 1,000; `kask-gri` ve `kask-lamba` ton farkı ≤ ilk Sade; 3,00'ün etkisi, ayrıntı, oynama, renk, kontrast).
- `eskicizgi.py`: 2,00 ve 3,00'te bir, iki ve üç kare önceki sınırların her birinde ortalama iz ≤ önceki paket ve ≤ Gerçek 2 (2,00).
- `acik-duvar3`: üç sınırın ortalaması, aynı güçte, ≤ Ekstrapolasyon.
- `tarak.py`: yeni açılan yerde ince hata, 2,00 ortalaması ≤ önceki paket.
- 3,00 ortalama kenar izi ≤ Ekstrapolasyon 3,00.

2,00'ta ortalama kenar izi Ekstrapolasyon'la da karşılaştırılıp yazılır, sınır değildir: ayar sahnelerinde geçilemedi (1,55'e karşı 1,42; fark dokulu zeminde).

Bir sınır bile aşılırsa öyle yazılır.
