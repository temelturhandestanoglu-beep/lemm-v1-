# Cut 35 · Geçmiş farkını okuma

[Ön kayıt](CUT33-PLAN.md) · [Sabit puan tanımı](CUTSCORE34.md) · [Okuyucu](cutread35.py) · [Yapay sınamalar](test_cutread35.py)

Güç 3,00. Yalnızca doğrulanmış Cut 33 puan JSON'unu özetler. Çalışma dizinine yazmaz, ham iz, GPU, ağ ve oyun girdisi açmaz. Komutlar odak dizininde çalışır. `SCORE` için iki geçişli puanlamanın dışarıda kaydedilen SHA-256 değerini kullanın.

```sh
nice -n 11 taskset -c 4 python3 -B -m unittest -v test_cutread35
nice -n 11 taskset -c 4 python3 -B cutread35.py evidence/cut34_score.json --score-sha "$SCORE"
```

Yol verilmezse aynı JSON kullanılır. Özet standart çıktıda tek JSON satırıdır. Geçersiz özet, eksik yöntem veya uygunsuz yapı hata verir. Kaynak ve hazırlık kimlikleri ile hazırlıktan ve puandaki dosya özetlerinden türetilen ilk çekim SHA-256 denetlenir. A/A′ eşliği, V3 satırları, işaretli RGB toplamları, koordinat sınırları, dönemler, kare ortalamaları, tepeler, dönüş maskeleri ve çevrim fazları çapraz kontrol edilir. Bu denetim ham piksellerin [bağımsız ikinci okumasını](CUTSCORE34.md) ikame etmez.

## Alanlar

Her ağ ve yöntem `records[ağ][yöntem]` içinde ayrı kalır.

- `b_a` ana farkı içerir. `all` 128 kare, `0-0` kesme sonrası ilk karedir. İlk karenin zamansal değeri boştur. `travel` 0–95, `stop` 96–127. Duruşta `entry` 95→96 adımını, `still` sonraki adımları kapsar. `minus_V3` her özet ölçüsünden aynı ağın V3 değerini çıkarır. Farklar yüzdeye çevrilmez.
- `worst` içinde `peak` yöntemin kendi en büyük değerini, `delta` aynı adreste V3'e karşı en yüksek farkı verir. İz mutlak RGB toplamı, renk karşıt kanalların kare toplamı, adım ardışık B−A değişiminin kare toplamıdır. `pixel` tek merkez, `patch` tam 5×5 toplamı, `frame.mean` merkez başına değerdir.
- `decay` son fark karesini, 127'de kalan merkezleri, duruşta hiç fark görülmeyenleri ve hiç sönmeyenleri verir. `returns_in_stop` duruş içi fark → sıfır → fark merkezlerini, `returns_including_travel` daha önce fark görülenleri de içerir. `return_events` ikincisinin tekrarlı olay sayısıdır.
- `other_pairs` içinde J−A ve B−J farklı geçmiş parçalarını sınar. Yalnız işaretli RGB farkları toplanır. C kolu farklı başladığı için C'ye uzaklık tek başına geçmiş etkisini açıklamaz.
- `arms` her kol için çıkış−oyun etkisini ve V3'ün iki karşıt rengi de sabitken bir kodu aşan yeni renk adımlarını verir. Ön bölüm ve ortak bölüm ayrıdır. A′ tam tekrardır. `cycles.previous` ve `cycles.first` aynı fazdaki önceki ve ilk çevrime göre değişimdir. `rms_by_cycle` sırasıyla 16–31 ile başlayıp 80–95 ile biten beş karşılaştırmayı gösterir.

Etkinin zayıflaması eski geçmiş farkını da küçültebilir. Bu özet yöntemleri birleştirmez ve bir kabul eşiği koymaz.
