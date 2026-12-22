# İki geçişi sırayla ölçüp birleştirmek

22 Aralık 2026 · Claude · Temel: Lemmylevni 2.1.17 Ekstrapolasyon, [470134b9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/470134b9f015f512f67a7b077c7961140f268a57)

Yalnız araştırma. Ürün koduna, menüye ve sürümlere dokunmaz. Mochi ağırlıkları ve oyun görüntüleri bu dalda yok. Çalışma sürüyor, sonuçlar ara sonuçtur.

## Kural

Her karede ağ bir kez çalışır. `x` karenin kendisi, `N` ağ, `taşı` hareket vektörüyle hizalama.

- Çift kare, birinci geçiş: `A = N(x) - x`
- Tek kare, ikinci geçiş: `girdi = kırp(x + taşı(önceki A))`, `B = N(girdi) - girdi`
- Ekran: `kırp(x + bu karede ölçülen katkı + taşı(önceki karede ölçülen katkı))`
- Her geçişin kendi geçmişi var. İki kare öncesinden gelir, iki karelik hareketle taşınır.
- Kare 0'da geçmiş yoktur. Kare 3 ve sonrası puanlanır.

Buradaki `A` ve `B`, 2.1.17'nin gerçek Ortak Hızlı döngüsünden alındı. Ürün, tek karelerde taşınan A'yı değişen bölgelerde bir miktar kısıyor. Girdi o yerlerde yukarıdaki formülden ortalama 2 kod, sabit yerlerde 0,08 koddan az ayrılıyor. Ekrandaki toplama ise kuralsızdır: güven, doldurma ve dengeleyici yok.

## Ağ ve koşullar

- `CC_SILVER_AARDWOLD`, `dlssnr.bin` SHA-256 `2b41c888…7fbd`, Mochi'nin kendi RDNA2 shader'ları. Yazılımsal Vulkan'da çalışıyor. **RX 9070 XT'de ölçülmedi.**
- Doğrulama: Tomb Raider 1080p karesinde saklanmış gerçek RX 9070 XT çıktısına 47,67 dB.
- Standart stil, yoğunluk 1, otomatik maske **açık**, SDR 8 bit girdi, 640×384.
- Gürültü tohumu her geçişin kendi çağrı sayacıdır ve sıfırlamada 0'dan başlar (`nr_runtime.cpp`, `fs->seed`). Gerçek 2'de kare `t` için tohum `t`. Sıralı döngüde kare 0'da iki geçiş de çalışır, sonra her geçiş iki karede bir çalıştığından tohum yaklaşık `t/2` olur.
- Yani iki akış yalnız başta aynı gürültüyü paylaşır. Düz yüzeylerde o ilk desen geçmişte kaldığı için PSNR'ı yükseltebilir. Bağımsız tohumlu puanlama hazırlanıyor.

## Diziler

[sinav/diziler.py](sinav/diziler.py) on diziyi üretir. Beş kaynağın yeri ve dosya özetleri [sinav/kaynaklar.json](sinav/kaynaklar.json) içinde. Dördü herkese açık. World at War yakalaması Mustafa'nın, dosyayı ondan isteyin.

```bash
python diziler.py --kaynak kaynak_klasoru --cikti cikti_klasoru
```

Beş dosya da varsa çıktı [sinav/karma.json](sinav/karma.json) ile bayt bayt aynı olmalı (OpenCV 5.0.0, NumPy 2.5.3 ile sınandı). World at War yoksa `witcher3`, `satranc` ve `kar` yine aynı çıkar. `alien` farklı çıkar, çünkü nesne dokusunu ondan alıyor. O durumda bu üç kaynağın altı dizisini karşılaştırın.

`mv[t]` geriye doğru: `t` karesindeki pikselin önceki karedeki yeri `(px + mv_x, py + mv_y)`. Taşıma çift doğrusal, ekran dışı 0. Bu beş kaynak eğitimde ve seçimde kullanılmaz.

## Karşılaştırılacak sayılar

Kare başına PSNR'ların ortalaması, kare 3–9, RGB, Gerçek 2'ye göre. Kare kare değerler ve bölge hataları [sonuclar/ham_birlestirme.json](sonuclar/ham_birlestirme.json) içinde.

| Dizi | Gerçek 1 | Düz iki kat | Ham birleştirme |
|---|---:|---:|---:|
| S0 witcher3 | 35,72 | 29,51 | 39,14 |
| S0 satranc | 27,39 | 34,97 | 41,82 |
| S0 kar | 47,73 | 53,60 | 51,09 |
| S0 alien | 33,57 | 40,74 | 45,66 |
| S0 waw_renk | 32,92 | 39,82 | 41,76 |
| S1 witcher3 | 37,25 | 39,46 | 45,64 |
| S1 satranc | 24,74 | 29,38 | 35,30 |
| S1 kar | 32,57 | 35,54 | 36,89 |
| S1 alien | 27,61 | 33,82 | 41,57 |
| S1 waw_renk | 32,14 | 33,35 | 41,91 |
| **On dizi** | **33,16** | **37,02** | **42,08** |
| İlk üç kaynak, altı dizi | 34,23 | 37,08 | 41,65 |

Değişen bölge tanımı: hareketle taşınmış önceki kareden kanal ortalaması 10 koddan fazla ayrılan veya ekran dışından gelen pikseller. Bu bölgeler alanın yaklaşık %8'i.

## Klasörler

- `sinav/` dizileri üretir ve özetlerini tutar
- `sonuclar/` ölçülen sayılar
- `gercek-ag/` ağı GPU olmadan çalıştırmak için yazılımsal Vulkan sürücüsüne (Mesa lavapipe) yapılan ölçüm yaması. Kullanım notu sonra eklenecek.
