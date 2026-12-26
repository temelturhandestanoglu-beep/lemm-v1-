# 1,00 daima tek geçiş olursa

**Bu yol elendi.** Güç aynı kalırken 1,00 tek geçişle birebir eşleşti. 1,00 ile yüksek güçler arasındaki her yöntem değişimi geçmişi yeniden başlatabildiğinden bu seçimi otomatik yapmıyoruz.

[Çalışma 51977819645](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51977819645) • [Birinci işlev](../evidence/one-base.txt) • [İkinci işlev](../evidence/one-alt.txt)

- Koşul seçicisine 62.400 ayar verildi. Yalnız Sade, 1,00, uygun iki geçiş, etkin NR ve açık deney seçicisi bir araya geldiğinde iki durum seçildi. Kare tekrarının istenip istenmediği iki olasılıktır. Kayıtlı ayarlar değişmedi.
- V3, doğrudan tek geçiş ve aynı seçimi elle yapmış bir kontrolle kıyaslandı. Denenen sabit güçler 1,00, 1,01, 2,00 ve 3,00. Hareket verisi kesintileri, kamera kayması, iki stil, koşu, örtüşme ve ışık sınandı. İki deterministik işlevde ayrı ayrı 3.216 kare çalıştı. Her birinde 1.200 kare için ağ girdisi, sıfırlama, görüntü, yöntem ve sahne elle yapılan seçimin aynısıydı. Tek geçişte her karede bir çağrı doğrulandı.
- Asıl maliyet 1,00'a girip çıkarken bulundu. Her 72 karede 1,00 → 2,00 → 1,00 → 3,00 → 1,00 → 1,01 dizisi yinelendi. Her satırdaki çağrı ve sıfırlama sayıları iki işlevde de aynı. Sıfırlamalar ağ çağrısı başına sayılır.

| Güç kaç karede bir değişti | Hareket kesintisi | Ağ çağrıları V3 → doğrudan | V3'ten fazla çağrı yapılan kare | Sıfırlama V3 → doğrudan |
|---|---|---:|---:|---:|
| 1 | Yok | 79 → 108 | 36 | 14 → 108 |
| 1 | Var | 96 → 96 | 6 | 49 → 96 |
| 3 | Yok | 79 → 84 | 12 | 14 → 36 |
| 3 | Var | 96 → 84 | 0 | 49 → 42 |
| 5 | Yok | 79 → 82 | 7 | 14 → 30 |
| 5 | Var | 96 → 85 | 1 | 49 → 40 |

Her işlevde 432 geçiş stres karesinin 62'sinde aynı karenin V3 karşılığına göre daha çok çağrı yapıldı. Toplam sıfırlama farkı +163. 1,00'ın üstünde de ilk işlevde 62, ikinci işlevde 54 kare V3'ten farklı çıktı. Bu sıklık tipik oyuncu davranışını temsil etmiyor. Sabit 1,00 FPS ve gecikme sonucu çıkarılamaz. V3'ün dönüşümlü geçmişi ile gerçek tek geçişin aynı olduğu varsayımı da geçersiz.

Koşu sırasında doğrudan yolun hiç iz bırakmaması, belleksiz örnek işlevde beklendik bir sonuç. Öğrenilmiş ağın geçmişi testte yok. Bu deneyde yeni alanın ilk üç karedeki ağ tepkisi yapay olarak susturulmadı. Kare atlama veya oyun içinde izlerin ortadan kalkması hakkında sonuç vermez.
