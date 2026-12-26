# Sade V4 • Dört komşunun hareket sınavı

26 Aralık 2026 · Araştırma dalı `work/lemmylevni-2.1.19-sade-v4` · Karar V3'ü korumak.

Amaç, dört komşunun 3.00'daki sabit kare kazanımını korurken açıkta kalan yüzeyin tonunu ve hareket kararlılığını en az V3 düzeyinde tutmak. Deneylerde ürün dosyaları değişmez. Üç ayrı koşuda geçici shader üretildi. V3 kaynağına uygulanan kalıcı bir yama veya kurulum dosyası yok. Karar kuralları PLAN.md, IZLEME.md, KAMERA.md, quiet/AXIS.md ve üst dizindeki ON-KAYIT.md içinde.

## Üç bulgu

1. **Yeni açılan duvar**. İlk yöntemde ek katkı yeni açılan yüzeyde kesiliyordu. Aynı yüzey hiç kapanmamışsa dört komşuyla aydınlık veya renk değişiyordu. Dört hız ve iki vekil ağdaki 32 eşlemede raw için bu bölgedeki ortalama mutlak değişim V3'e göre ön planlı kayıtta 0, boş kayıtta 0,727 koddu. Farkın bu kısmı eski nesnenin rengi gibi yorumlanmamalı. V3 kaynaklı izler ayrıca var. blend ile farkın bu bileşeni 0,354 oldu. İlk üç karedeki toplam fark 6,504'ten 5,918'e indi. V3 ise 5,832. 32 durumun 23'ünde blend V3'ten daha yüksek fark verdi.
2. **Taze geçiş**. A ölçülüyorsa ikinci katkı saklanandan, B ölçülüyorsa taze değerden okunuyor. Kendi geçişinin taşınmış eski değeriyle arasındaki fark için 36 katsayı çifti sınandı. Seçilen 0,50 ve 0,25 katsayılarında yeni dört hız ve iki işlevin sekizinde de CPU üzerinde zamansal RMS azaldı. Farkın ortalaması V3'te 0,355, raw'da 0,361, axis'te 0,311. Ancak başlangıç sırasına bağlı hata bir koşulda büyüdü. Eski B yanlış taşındığında aynı geçişteki fark öteki geçişin doğruluğunu kanıtlamıyor.
3. **Titreme**. Güven ve hızla düzeltmeyi kapatmak, görüntü kendi başına sabitken bile katkıyı oynatabiliyor. CPU üzerinde yalnız güven ve yaş verisi değişen düz duvarın zamansal hatası V3 ve raw için 0, both için 0,371 ve blend için 0. Yarım piksel dur-kalk sınavında sırasıyla 0,742, 0,768, 1,181 ve 0,771. Sıfır sonucu yalnız belirtilen giriş için geçerli.

**Ağ kesintisi olmadan kontrol**. İki ağ, üç zemin, 30 ve 60 kaynak kare/sn, toplam 12 eşleme. İlk üç karede kanal başına ortalama mutlak fark V3 0,91018, raw 1,30345, blend 0,91033. 12 eşlemenin altısında blend, V3'ten kötü. İki kod üstündeki alan oranı %7,92 → %24,15 → %8,62. 4–7. kare farkı 0,612 → 1,184 → 0,575. Kontrol alanı 0,00952 → 0,04886 → 0,00775. Renk farkı 0,586 → 1,304 → 0,634. Bir ölçüde yaklaşmak bütün koşulları karşılamıyor. Tamamen açık komşu kontrolü full ilk üç karede 0,880 sağlıyor ama aynı anda dalgalanmayı 0,480'den 0,520'ye yükseltiyor.

## Ölçümün anlamı

- [Kaynak kareler](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack) aynı Witcher 3 sahnesine ait dokuz JPEG. 310.9.16, Small FP8, RenoDX. X giriş, A ve B kayıtlardaki ilk iki AMD geçişi. U önceki güç formülünün görünen RGB üzerinden tahmini. Sabit karşılaştırma B+U'dan başlar. N1 ve N3, NVIDIA DLL'inin bir ve üç değerlendirmesine karşılık gelen referanslar. Oyundaki 3.00 üç gerçek çağrı anlamına gelmez. Üstteki 192 satır çıkarılır. Daha önce ayrılan 32 bölgede stil başına 373.248 piksel. Standard, Natural ve Cinematic için N3 RMS azalması %7,59, %9,72 ve %10,21. N1 hatası artar. Üç stil tek sahnedir. Gerçek shader yalnız belirli nötr stil ve yoğunluk koşullarında bu ek hesabı açar. Sabit test etkin formülün vekilidir.
- Ek katkı, dört komşudaki ikinci katkının kırpılmış yarı değerlerinin ortalamasını kullanır. Merkezdeki U'nun yönünde, büyüklüğü 1,5 × |U| ile sınırlı destek hesaplanır. Fark = 0,84 × destek − 0,46 × U. Ek düzeltme işlem uzayında kanal başına ±2/255 ile sınırlıdır. Sonraki renk dönüşümleri ve yuvarlama ekranda aynı sınırı garanti etmez. center belirsizlikte V3'ün kendi güç katkısının %38'ine döner. blend hızlı aç/kapa yerine merkez ile komşuları karıştırır. both, risk ve calm çarpımıdır. axis ve soft için KAMERA.md'ye bakın.
- 384 × 216 Lavapipe deneyi gerçek RenoDX ana kodu ve Sade shader'ını çalıştırır. tests/fast217.comp işleminde iki deterministik vekil vardır. Eğitimli Mochi veya NVIDIA modeli yoktur. Hareketli nesne ve boş duvar eşlenir. Nesnenin 2 piksel çevresi hariç tutulur. Eşlenmiş fark iz, aydınlık ve renk farklarını birlikte kapsar. 0 numaralı test koyu duvardır. 1–3 için ağır koşul yeni açılan alanda üç kare boyunca ağ çıkışına kendi girdisini kopyalar. intact kontrolü bunu yapmaz. 4–7 için iki farklı renkte ışık iki farklı karede söner. İlk altı kare izlenir. Birleşik ortalamalar koşullara eşit ağırlık verir. Kare sayıları yöntemler ve eşlenmiş tekrarlar dahil iş yüküdür.
- KROW sırası read_ci.py içindeki K ve D dizileridir. area 0–1 aralığında bir orandır. trail, control, fluct ve tail mutlak fark ortalamalarıdır. fgChange ve bgChange her iki eşin kendi V3 karşılığından değişimini ölçer. imbalance aynı piksellerde bu iki değişimin işaretli farkının mutlak değeridir. Pan ölçüleri RMS olup ilk iki deneydeki mutlak ortalamalarla karıştırılmamalıdır. Kısa deneylerden türetilen sayılar bağımsız kullanıcı cihazları veya görülme olasılığı değildir.
- CPU sınamalarında önceki geçiş ve görüntü bilgisine kontrollü hata eklenir. Tam V3 güven hesabı, hareket ve Look geçmişi simüle edilmez. red.py koşulsuz katkının güvenilmez merkez ve komşuya sızmasını gösterir. both bu dar koşulu geçer. Yeni yüzeye bir miktar güç vermeyi sürdüren yöntemler bu testi geçmiş sayılmaz. Ortak kabul sınırları gevşetilmedi.
- Sekiz V3 dosyasının özeti doğrulandı. İlk iki deneyde 1.00 ve 2.00'ın her biri için bir figür ve bir ışık sahnesinde tam çıktı eşitliği sınandı. Aynı ağ girdisi, sıfırlama ve geçiş sayısı denetlendi. Statik görüntü okuma/yazma ve bariyer sayıları aynı. Ek aritmetik var. GPU süresi, FPS, %1 düşük FPS, p95/p99 ve girişten görüntüye gecikme ölçülmedi. 30 kaynak kare/sn testi kare üretimi açık 30 → 60 deneyi değildir.

## Doğrulama kayıtları

- [İlk koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51989120592) · ad1d89b4 · 2 × 1.920 kare
- [Duvar ve kontrol](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51990002268) · d9143a09 · 2 × 3.600 kare
- [Kamera sınavı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51990700384) · 182be4f5 · 2 × 1.056 kare

## Tekrar

Python 3.12, NumPy ve Pillow kullanıldı. Çalışma klasörü koruma. Hızlı kayıt kontrolü için ilk iki komut yeterli. Tam sayısal tekrar için data altındaki dokuz özgün JPG gerekiyor. Dosya özetleri pins.json içindedir.

```sh
python -B read_ci.py
python -B read_pan.py
python -B replay.py data
```

Vulkan yürütmesi için GitHub dalındaki kaynak ağacı, V3 SPIR-V klasörü ve mevcut Linux Vulkan iş akışındaki bağımlılıklar gerekir. Dal kökünde aşağıdaki komutlar çalışır. Her koşu aday shader'ları ayrı geçici dizinde derler. CI'da ilk adım mevcut confirm denetimiydi. Yeni deneyler için ana iş akışını değiştirmek gerekmez.

```sh
lab=arastirma/sade-v4/koruma
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B "$lab/static.py" . --build
for run in run follow pan; do
  for mode in base alt; do
    EDIT="$mode" bash "$lab/$run.sh" "$V3_SPV"
  done
done
```

## Kesirli hız ve uzun dizi kararı

Üçüncü Vulkan deneyinde 0,125–0,75 piksel/kare arasında altı kesirli hız ve iki vekil ağ kullanıldı. Örnekler aynı sahnenin tekrarları. Sınırlı A/B'nin ortalama zaman hatası 0,56539, V3 0,56561, raw 0,56847. Ortalama çok yakın olsa da 12 koşulun yedisinde V3 geride bırakılamadı ve hata arttı. Dur-kalk RMS 0,42312 ile V3'ün 0,42117 değerinden kötü. Kenar bandı RMS 5,21273'ten 4,92489'a indi. V3 4,79822 ve 12 koşulun tümünde daha iyi. 0,125 hızında piksel merkezi son üç karede şerit sınırını geçmediği için açılma maskesi boş. Geriye kalan 10 kesirli koşulda açılan yer RMS V3 10,670, raw 11,026, sınırlı A/B 10,990. 1 ve 2 piksel/kare kontrollerinde boş eşteki zaman farkı sıfır. Bu kontrol nesne kenarlarının temiz olduğunu kanıtlamaz.

Dört kesintisiz CPU dizisinin her biri 2.048 adım. Yöntemler aynı girişleri paylaşıyor. V3, raw, axis ve soft için sırasıyla harekette RMS 0,578 / 0,646 / 0,591 / 0,614. B kasten yanlış taşındığında 5,537 / 6,080 / 6,470 / 6,113. Kısa dizideki iyileşmeye rağmen uzun testte ve Vulkan'da kabul koşulları sağlanmadı. Hiçbir aday dağıtıma önerilmedi.

### Yeniden üretme ve kapsam

- Ana rapor için önce read_ci.py ve read_pan.py çalıştırılır. Sonra `python -B panel.py rapor.html` ve Node kuruluysa `python -B check_panel.py rapor.html` ile 20 tablo ve 17 seçim sınanır. Görsel tarayıcı kontrolü yapılmadı.
- Özgün kareler ve büyük statik derleme dökümleri deney arşivinde tutuldu. Sayısal tekrar temiz bir geçici dizinde üretilen 12 dosyayı kayıtlı verilerle karşılaştırır. Yuvarlama farkları için göreli 1e-8 ve mutlak 1e-9 tolerans uygulanır. Sabit gösterimde 8 bit piksel eşitliği ayrıca aranır.
- Vulkan ölçümleri evidence altındaki ham işaretli satırlardan üretilir. İlk ve ikinci koşunun ortak 48 V3/raw satırında tüm ortak ölçüler birebir eşleşti. Üç iş akışında toplam 13.152 kare işlemi var. Ürünle kıyaslanan 8 dosya değişmedi. Geçici test çağrısı kaldırıldı. Kurulum paketi, ürün güncellemesi veya yayın yapılmadı.
- İz sorununun kalan kısmını ayırmak için aynı hareketli sahnede ilk iki ham katkı, hareket, görünürlük ve ekran çıktılarının birlikte kaydedilmesi gerekir. Eski B'nin yanlışlığını yalnız A'nın kendi geçmişiyle kıyaslayarak saptamak mümkün olmayabilir. Eşlenmiş oynanış ve donanım zamanlaması olmadan bu sonuçlar gerçek oyun kararı vermez.
