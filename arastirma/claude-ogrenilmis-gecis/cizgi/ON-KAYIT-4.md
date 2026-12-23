# Ön kayıt 4: 3,00 için üç zorunlu ölçü (23 Aralık 2026, 03:55)

Sonuçlar görülmeden yazıldı. Sınavın ağ kayıtları bitti ya da sürüyor; hiçbir çıktı karesi açılmadı ve puanlanmadı. Kural bundan sonra değişmez.

**Kural:** `kural4.patch` (taban `41fa0fa7`, üçüncü sınavın kuralı), `il.comp` SHA-256 `2ea00aa99ecdfb8649735c622191801b013e743cfcdf14628622080554307b85`, derlenmiş `renodx_il_sade.spv` `f1bd9ab0d4e74667bbc9538bcb61d2cf30475f3dce2e09e19ad1dd704b795e73`. 2,00 yolu değişmedi: üçüncü sınavın 10 sahnesinde 2,00 çıktısı bayt bayt aynı. Ağın girdisi ve geçmişi de aynı.

**3,00'te ne değişti:** ağ, yeni açılan yere önce figürün gölgesini çiziyor ve bunu birkaç karede düzeltiyor. 3,00 o gölgeyi de büyütüyordu. Artık yeni açılan yerde büyütülecek pay, aynı renkteki oturmuş duvardan alınıyor; yer oturdukça kendi payına dönüyor. Ne kadar yeni olduğu derinliğin son altı karesinden okunuyor.

**Ayarlandığı sahneler:** üçüncü sınavın 10 sahnesi (artık görülmüş sayılıyor). Orada 3,00: ortalama kenar izi 2,820, açık duvar 0,870, kask arkası ton 1,296. Pay dar; yeni sahnelerde kalabilir.

**Sınav:** `sinav4_veri.py` (SHA-256 `3e0ac18779c22c47c174a97eff97244e9bbf75b9d7955119584924966f8d8f6a`), 10 yeni sahne × 10 kare: `kask-koyu`, `kask-tugla`, `kask-yavas`, `acik-duvar2`, `kamyon`, `capraz`, `sutun`, `sis`, `patlama`, `asagi`. Mochi'nin gerçek büyük ağı, 640×384, yazılımsal Vulkan. Oyun ve RX 9070 XT değil.

**Tek puanlama:** `skor.py` + `sinav4_olc.py`. Karşılaştırma ilk paketteki Sade (`53c9bb8d`), referans Gerçek 2 (2,00). Gerçek 2'nin 3,00 karşılığı yok.

## Üç zorunlu ölçü (kullanıcının sınırları, 3,00)

| Ölçü | Üçüncü sınavdaki sayı | Yeni sahnelerdeki karşılığı |
|---|---|---|
| Ortalama kenar izi | ≤ 2,836 | ≤ bu sahnelerin Gerçek 2 ortalaması (2,836 da öyle çıkmıştı) |
| Açık duvar izi | ≤ 1,000 | `acik-duvar2` ≤ 1,000 |
| Kask arkasındaki ton farkı | ≤ 1,351 | üç kask sahnesinin her birinde ≤ ilk Sade (1,351 da öyle çıkmıştı) |

## Görüntü korunuyor mu (2,00 ve 3,00)

| Ölçü | Geçme sınırı |
|---|---|
| 3,00'ün etkisi (3,00 ile 2,00 arasındaki fark) | ilk Sade'den az olamaz |
| Ortalama kenar izi (2,00) | en çok Gerçek 2 |
| Gerçek 2'ye uzaklık (2,00) | en çok %1 fazla |
| Eski resmin baskısı | ortalama ilk Sade'yi geçmez |
| Ayrıntı gücü | ortalama en az 0,985 katı, sahne başına en az 0,95 katı |
| Oynama ve tek/çift kare farkı | ortalama ilk Sade'yi geçmez; sahne başına hem %10 hem 0,10 kod aşılırsa kalır |
| Renk ve ışık (L, a, b ortalaması) | sahne başına ilk Sade'den 0,5'ten az sapma |
| Kontrast (parlaklığın standart sapması) | sahne başına ilk Sade'nin 0,99–1,01 katı |

Bir sınır bile aşılırsa sınavdan kalmış sayılır ve öyle yazılır.
