# Lemmylevni 2.1.3 · Oyun analizleri

RX 9070 XT · 2560 × 1440 · Aralık 2026

Aynı sürüm adıyla farklı çekirdekler kullanıldı. Aşağıdaki iki rapor farklı oturumları inceliyor.

## Yayımlanan sürüm · World at War

[Lemmylevni-2.1.3-World-at-War.html](./Lemmylevni-2.1.3-World-at-War.html) dosyasını GitHub’dan indirip tarayıcıda açın. Etkileşimli grafik, ilk sunumdan itibaren geçen süreyi ve 259 aralığın kaynak kare hızını gösterir.

[Kaynak `23139d5`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/23139d5cd82a33fbc9558650b26aa9345585d342) · 32 bit DX9 · Mochizuki NR · XeFG 2× ve 3×

- Köprünün ilk ve son sunum kaydı arasında 38 dakika 46 saniye geçti. Sayaç 155.400 kareye ulaştı. Örneklenen 260 sunumun tamamı başarılıydı.
- Son çarpan değişiminden sonraki 27 dakika 39 saniye boyunca XeFG kapatma kaydı yok. Optimize model sonrasındaki 179 aralığın 176’sında kaynak hızı en az 70 FPS oldu. İki geçici yavaşlamanın nedeni bilinmiyor.
- Açılışta 2× yerine 3× seçilmesi ayrı bir CPU testinde yeniden üretildi. Bu bulgu 2.1.3’ün kayıt ve otomatik seçim davranışına ait. Ekrana ulaşan ara kare sayısı ve giriş gecikmesi ölçülmedi.

## Test çekirdekleri · Üç oyun

[Lemmylevni-2.1.3-Uc-Oyun-ve-Dogrulama-Raporu.md](./Lemmylevni-2.1.3-Uc-Oyun-ve-Dogrulama-Raporu.md) ilk oyun oturumlarını, kare eşleştirme deneyini ve sonraki test paketinin kontrollerini ayrı bölümlerde sunuyor.

| Oyun | Gözlem | Ölçüm sınırı |
|---|---|---|
| Assassin’s Creed IV Black Flag | Hareket düzeltmesi 11.340 karede 8.092 vektör konumunu değiştirdi. | Ayarlar değişti. Görsel kazanç ve sabit 4× performansı ölçülmedi. |
| Call of Duty World at War | `d6f23af` çekirdeğinde 160 saniyelik bölümde 47,99 gerçek FPS ve 143,98 sunulan FPS kaydedildi. | Hızlı dönüşte iz ve renk bozulması başka bir bölümde bildirildi. |
| Warhammer 40.000 Space Marine Remaster | Kare üretimi kapalıydı. İkinci örnekte NR sonucu iki kare geriden geldi. | Aynı konumdaki renk farkı farklı sahne anlarından etkilenebilir. |

**Ek kayıt** · *Lemmylevni 2.1.3 Kararlılık İncelemesi*, sayfa 3, düzeltilmiş `7aaf213` test çekirdeğiyle yapılan ayrı bir World at War oturumunu da özetliyor. 3× → 4× geçişinde XeFG kısa süre kapandı ve yeniden etkinleşti. Sonraki kayıt yaklaşık 14 saniye sürdüğünden uzun süreli 4× kararlılığı bilinmiyor.
