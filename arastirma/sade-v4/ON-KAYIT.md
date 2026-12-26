# Sade V4 araştırması • 26 Aralık 2026

Temel `08e6440e1a0250d5216ef05683cd36f4d92cb896`. Çalışma yalnız `work/lemmylevni-2.1.19-sade-v4` dalındadır. Şu anki V3 seçeneklerine, ürün koduna, kurucuya, FG ve gecikme ayarlarına dokunulmaz. Deneysel shader yalnız geçici klasörde üretilecek. Paket ve yayın yok.

## Amaç

Son hedef, hem 2,00 hem 3,00 için eş ayarlarda orijinal NVIDIA DLSS 5 NR görüntüsüne yakınlık. 310.9.16 varsayılanı Small ile, preset 1 / 310.8.0 Silver ile eşlenir. NVIDIA tarafında doğrulanmış aynı şiddet yoksa tek değerlendirme referansı olarak raporlanır. 2,00 ve 3,00 NVIDIA ön ayarları değildir. Gerçek 2 ikincil kıyastır. Aynı sahnenin özgün ve işlenmiş kareleri arasındaki değişimin benzerliği de ölçülür. Tek resim, yapay ağ, eski Linux sonuçları ve standart model OPTIMIZED veya oyun kabulü sayılamaz.

## Önceden belirlenen sınav

1. V3 kaynak özetlerini doğrula. Önce kör noktaları göster. Bozuk girdi, kaydırılmış görüntü ve hiç çalışmayan aday başarısız sayılır. Mevcut eşikler değiştirilmez.
2. İlk deneyde 2,00 bit düzeyinde korunur, yalnız 3,00 ek katkısı yeni açılan koyu alanda ölçülür. İkinci hipotez iki güçte de güvenilmez geniş ton bileşenini sınar. V3'ün 2,00 ve 3,00 çıktıları daima ayrı kontrol olarak tutulur.
3. Koyu yüzey, örüntülü zemin, yüksek kontrast, kontrol duvarı, hızlı dönüş, efekt, kesme ve vektör kaybı. Aynı fiziksel hızda 30, 45, 60 ve 90 kaynak kare/sn. 30 + 2× için kaynakla üretilen kareyi eş sayma. A ve B dönüşleri, derinlik, farklı renk tepkileri. Tasarım sahneleri ile sınav sahneleri ayrı. İkinci sınavda kural ve eşikler değişmez.
4. Aynı yüzeyin figürlü ve boş eşlerinde ilk üç karelik iz alanı (>2 RGB kodu), ortalama mutlak fark, en kötü sahne, önceki sınırlardaki basamak, zamansal değişim ve hiç kapanmamış kontrolü ayrı ölç. Başarı için iz azalmalı, kontrol hatası, en kötü sahne, renk sapması, titreme ve basamak artmamalı. Sabit yüzeyde ayrıntı korunmalı. Efektin ardından ilk iki kare ayrı değerlendirilir, 6. kareye kadar izlenir. Kayıtlar yuvarlanmadan karşılaştırılır.
5. V3 ile aynı ağ girdisi, sıfırlama, geçmiş ve çağrı sayısı. Isınma veya yeniden başlama dışındaki Sade karelerinde bir çağrı. Yeni doku okuması, ek geçiş ve bekleme ekleme. Kod maliyeti GPU zamanı değildir.
6. İlerlemek için bağımsız sahnelerde bütün koşullar birlikte gerekli. Tek olumlu ortalama yeterli değil. Fiziksel RX 9070 XT üzerinde aynı sahnede V3/V4/V3 tekrarı, FPS, %1 düşük FPS, p95/p99 kare süresi ve girişten görüntüye gecikme gerekir. Ölçülmeyen artış sıfır yazılmaz. Gerçek RTX kayıtları ve oynanış sonuçları gelmeden kabul yok.

İlk bulgu için [V3 genel sınavı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a6137128610d755a4e1cf4bc10827eaf0eaf1ce1/arastirma/genel/GENEL-SONUC.md) ve [patlama deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a6137128610d755a4e1cf4bc10827eaf0eaf1ce1/arastirma/2.1.19/patlama/SONUC.md). V3'teki iz veya hatanın V4 ile düzeleceği varsayılmıyor.
