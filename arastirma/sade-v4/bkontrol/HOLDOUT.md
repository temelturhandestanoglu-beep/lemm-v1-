# Bağımsız yanlış katkı ve aynı hareket sınaması

Yeni adayların koduna veya sonuçlarına bakılmadan hazırlanan CPU deneyi. [Ön tasarım](DESIGN.md), [deney](holdout.py), [önceki yöntemlerin sonuçları](previous.json). Gerçek görüntü, oyun, V3’ün güven ve boşluk onarımı, sinir ağı, Vulkan, GPU süresi ve gecikme ölçülmedi.

## Tekrar

Python 3 ve NumPy. Aday fonksiyonları aynı modülde olmalı. quiet.py ayrı yerdeyse --quiet ile tam yol verin. Python betiğine yalnızca güvenilen yerel modüller verin.

```sh
python -B holdout.py --candidate /yol/koruma/model.py --names raw,both,blend --out tekrar.json
python -B validate.py
```

Doğrudan V3 ekran denetimi her zaman B+u. Aday fonksiyonları fn(x,a,b,u,slot,other,own,trust,age,mv) çağrısıyla son RGB değerini verir. Yalnız 0–1 aralığında sonlu, girdi boyutunda çıktı kabul edilir. summary içindeki mean, koşul başına ölçümlerin eşit ağırlıklı ortalamasıdır. better ve worse, aynı koşuldaki V3 denetimine kıyasla 10⁻⁸ koddan fazla farkları sayar.

## Anlık hata

- Kaynak 101×59 örnekli iki renk alanı, iki yerel renk dönüşümü. Slot 0 ilk katkı günceldir ve yanlış ikinci katkı doğrudan eklenir. Slot 1 ikinci katkı günceldir ve girdisi hatalı A üzerinden yeniden hesaplanır. Doğru ve bozuk eşte hareket, özgün görüntü, yeni yüzey ve güven sinyalleri aynıdır. Vekil renk dönüşümleri konuma özel filtre kullanmaz. Böylece maskenin dışındaki anlık sızıntı, katkı birleştirme kuralından kaynaklanır.
- Yabancı katkı %20, %65 ya da %100 karışır. Hata alanı 15 ayrı tek piksel, 123 piksellik üç sütunlu eğik şerit veya 43×27 yama. Yamanın beş piksel içerideki 33×17 merkezi ayrıca puanlanır. Gizli hata, tam işaretleme ve yalnız yamada bir piksel genişliğindeki iç kenarı işaretleme sınanır. Toplam 168 temiz-bozuk karşılaştırma. hidden, güven tam ve yaş sıfır. marked, maske içinde güven sıfır ve yaş bir. rim, yalnız kenar işaretlidir.
- rgb, color ve area_gt2, maske içinde yöntemin kendi temiz eşine göre sırasıyla RGB RMS, R−G ve B−G hatası RMS ve en az bir kanalda iki kodu geçenlerin yüzdesi. inside yalnız yama merkezidir. halo, maske dışındaki bir piksellik 8 komşulu halkada RMS. far_peak, maskeden üç pikselden daha uzakta en büyük kanal farkı. Ölçek 0–255. Geniş alanda güçlü hata özellikle kurgulandı. Oranlar oyun içindeki sıklık değildir.

## Aynı hareket

Durağan, tam çapraz (1, −1) ve kesirli çapraz (0,4375, 0,3125) piksel/adım. Her birinde 6 ileri, 6 sabit, 6 geri, 6 sabit. Toplam 12 dizi × 2 başlangıç sırası × 24 adım. İlk iki adım ısınmadır. Akış her iki katkıya aynı şekilde uygulanır. Ham katkılar yeniden konumlandırılır ve yalnız güncel slotun katkısı saklanır. Ekran sonucu geri beslenmez. Kesirli hızda doğrusal taşımadan doğan örnekleme farkı da ölçülür.

rgb, temporal, phase ve start_stop, geçici bozulma uygulanmadan önceki üç tam vekil geçiş hedefine göre hesaplanır. temporal aynı konumdaki hata değişimini izler. phase farklı başlangıç sıralarını karşılaştırır. fault, inside ve fault_temporal ise yöntemin aynı harekette kendi temiz eşine uzaklığını verir. 5–19. adımlarda yalnız A güncelken okunan B katkısı, işaretsiz yama içinde %65 bozulur. Yanlış okunan B, güncel A’ya aktarılmaz. Bu nedenle hata kontrolü ekrandaki geçici duyarlılığı gösterir. Kalıcı ağ belleği hakkında çıkarım yapılamaz.

## Önceki kollar

Gizli B yamasının merkezinde V3 11,171, raw/both/blend 12,232 kod. Yalnız kenar işareti iç bölgeyi korumadı. Tam işaretlemede both V3’e döndü. Hatasız tam çapraz harekette V3/raw/blend zamansal hata sıfır, both 0,610 kod. Kesirli harekette blend ortalaması 1,267 ile V3’ün 1,272 değerini az farkla iyileştirse de dört koşulun ikisinde geriledi. Bu deneye özel sonuçlardır.
