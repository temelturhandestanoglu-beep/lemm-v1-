# Sade V4 · 25. seri geliştirme kayıtları

Bu paket yazılımsal Vulkan ile daha önce üretilen RGB8 ölçümlerini yeniden hesaplar. İki vekil ağ, dört yapay koşul ve 3,00 güç kullanıldı. Karşılaştırma 12 yeni yöntem ile V3, Aspen, Plum ve Variance kontrollerini kapsar. **V3 kullanımda kalır.** Bu paket bağımsız sınav verisi, fiziksel GPU ölçümü veya oyun performansı sonucu içermez.

## Çevrimdışı tekrar

Arşivi açın. Python 3.10 veya sonrası ve NumPy 1.22 veya sonrası yeterli. Paket dizininde çalıştırın.

```sh
python3 -B replay25.py > tekrar.csv
python3 -B -m unittest -v test_replay25
```

Yalnız sayısal tekrar için GPU, Vulkan, ağ ağırlıkları ve oyun dosyaları gerekmez. Doğrulama bitmeden CSV yazılmaz. Betiğin sonuna paket dizinini vererek farklı çalışma dizininden de okuyabilirsiniz. Paket içindeki birim sınaması 128 veri satırını yeniden hesaplayıp `metrics.csv` ile karşılaştırır. Depoda ham dosyalar olmadan çalıştırılan sınama, altı kayıt özetinin ve küçük sentetik örneklerin denetimiyle sınırlıdır.

Bütün dosyaları ayrıca denetlemek için `sha256sum -c SHA256SUMS` çalıştırılabilir. Liste aktarım hatalarını yakalar. Özgünlük için güvenilen bir yerden alınmış paket özeti gerekir.

## Kayıtların düzeni

| Ham dizin | Ölçüm kaydı | Kullanılan yöntemler |
|---|---|---|
| orchard | surface_orchard | V3, Aspen, Plum ve ortak işaretler |
| weight24 | weightstats | Plum, Variance |
| transfer25 | transportstats | Plum, Odds, Curve, Bridge |
| relay25 | relay25stats | Plum, Link, Chord, Relay |
| shear25 | shear25stats | Plum, Shear, Gain, Ridge |
| reach25 | reach25stats | Plum, Cadence, Reach, Witness |

Her `samples` alt dizininde A ve B vekil ağları için sırasıyla `base.bin` ve `alt.bin` ile günlükleri var. Eski kayıtlardaki diğer yöntemler özgün ikili dosya bütünlüğünü korumak için yerinde durur. Dört yeni gruptaki 768'er yazılımsal Vulkan karesi, toplam 3.072 geliştirme karesi demektir. Buraya eski denetimler katılmadı. İkili dosyalar tam ekran video yerine seçili merkezlerin eşli örneklerini taşır.

Koşul sırası Düz 30, Işık, Düz 60 ve Doku 30'dur. Sırasıyla 11.172, 77.044, 4.746 ve 11.172 merkez var. Başlıksız uint8 dizisinin her koşuldaki eksenleri yöntem, olaylı ve olaysız eş, altı açık yaş, merkez ve RGB'dir. İlk iki dizinin tam yöntem sırası `replay25.JOBS` içindedir. Orchard'ın son düzlemi RGB yerine işaret taşır.

Altı sabit JSON özeti `replay25.py` içine yazıldı. Bunlar 12 günlük ve 12 ham dosyanın SHA-256 değerlerini de bağlar. Betik her yöntem kesitini, altı yaşın ve beş geçişin tamsayı toplamlarını ve Plum tekrarlarını denetler. Her yeni yöntemin olaysız eşini ve erken koşul dışındaki merkezlerini Variance ile karşılaştırır. Erken koşulda yeni yüzey işareti pozitif, boşluk sıfır ve geçmiş geçersiz olmalı. Bu maske etki için gerekli koşuldur. Değişen her olaylı merkez, yaş ve yuva sırasıyla kayıtla eşleşir.

## Sayıların yorumu

İşaretli hata, yöntemin olaylı RGB8 çıktısından kendi olaysız eşini çıkararak bulunur. İz, 6 yaş ve 3 kanalın mutlak hata ortalamasıdır. Dalgalanma, aynı adresteki 5 ardışık hata değişiminin üç kanaldaki karesel ortalamasının kareköküdür. Renk, R−G ve B−G hata farkları için aynı kök ortalama kare ölçüsüdür. Uyaran değişimi altında bu ölçüler hızlı sönmeyi de cezalandırabilir. Olaysız eş hedef oyun görüntüsü değildir.

`metrics.csv` içinde `trail`, `temporal`, `chroma` ve `rms` kod birimindedir. `absolute` ve `movement` sırasıyla mutlak hata toplamı ve geçişlerin kareleri toplamıdır. `age1` ile `age6` yaşa göre iz değerleridir. `moved_vs_variance` olaylı çıktıda değişen merkez ve yaş çiftlerini sayar.

Yerel sütunlar aynı yaşta, aynı gerçek karede ve tamamı ölçülmüş 5×5 komşuluklar içindir. Her yöntemin V3'e göre hata toplamı farkı en büyük pencere, her ölçüde ayrı seçilir. `absolute_delta` kod, `movement_delta` ve `chroma_delta` kod² cinsindendir. Pozitif fark kayıptır. `x`, `y` pencere merkezinin sıfır tabanlı adresidir. `frame` sıfırdan, `age` birden başlar. Geçişte sonraki kare kullanılır. Aspen'in V3 karşısındaki yerel konumu bu tekrar için ayrıca hesaplandı. Diğer yöntemlerin konumları ve toplamları özgün kayıtlara karşı da sınandı.

Örneğin Witness, Işık B'de ortalama renk hatasını azaltırken ilk açık yaşta (373, 199) merkezli pencerede 728 kod² renk hatası üretti. V3 aynı yerde 105 kod² üretti. Bu koşulda Witness ile Variance birebir aynıydı. Bu yerel kaybı tek başına Witness'ın yeni komşu seçimine bağlayamayız.

## Kapsam

`Sade-V4-Tasima-25.html` internet bağlantısı gerektirmez. Özgün yöntem planları, ölçüm betikleri, uyarlanmış yakalama kaynakları ve 15 V4 gölgelendirici inceleme içindir. Ana depoya bağımlı olan bu betikleri çalıştırmak sayısal tekrar için gerekli değildir. Deney günlüklerindeki kurulum süreleri FPS ölçüsü değildir. Paket uygulama güncellemesi veya çalıştırılabilir dağıtım içermez.
