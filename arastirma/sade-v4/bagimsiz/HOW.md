# Bağımsız üst seviye denemelerini tekrarlama

## Kayıt kontrolü

Arşivi boş klasöre aç. Kökten çalıştır. Python 3.11 veya üzeri, NumPy ve Pillow kullan. Python denetimlerini devre dışı bırakan -O seçeneğini kullanma.

```bash
sha256sum -c SHA256SUMS
cd bagimsiz
python3 -B records.py
python3 -B results.py
python3 -B verify.py
python3 -B checks.py
```

Dört çalışmadaki sekiz işin her biri 590 satırdır. V3 önceki denge ölçümleriyle eşleşmelidir. Dört tur × 126 satır = 504 kontrol karşılaştırması. Tekrar eden 378 satır bir kez sayıldıktan sonra 17 yöntem için sırasıyla 238 hata enjeksiyonu, 272 kamera, 884 duvar, 748 eşlenmiş olay satırı kalır. Sayıların her biri birden fazla kareden türetilir. verify.py ayrıca 15 bozulmuş örneğin reddini denetler. Başarılı doğrulama, kayıtların kullanılabildiğini gösterir. Ürün kabulü ayrı değerlendirilir.

## CPU tekrarları

Arşivin ayrı bir kopyasında kökten `bash bagimsiz/repeat.sh` çalıştır. Bu işlem yalnız hesaplama sonuçlarını yeniden yazar. Donanım, Python ve kütüphane farkları son basamakları değiştirebilir. V3 ekran çıkışı adaylara verilmez. Uzun akışta sahte bir alan ve yön testinde sahte RGB katkısı kullanıldığında adayların sonuçlarının değişmediği ayrıca doğrulanır.

Yön ölçüsü DIRECTIONAL.md belgesindedir. Girdiler bagimsiz/data ve bagimsiz/textures içindedir. Görüntülerin özeti sırasıyla koruma/pins.json ve textures/sources.json ile doğrulanır. Git kopyasında fotoğraflar yoktur. Mutlak dizinlerini repeat.sh komutuna ilk iki argüman olarak ver. Önceki denemelerden alınan Python dosyaları, C++ parçaları ve sayısal denetimler kökteki kardeş dizinlerdedir.

Rapor ve deney arşivini yeniden oluşturmak için Pandoc ile lxml gerekir. Çıktı dizini ayrı olmalıdır.

```bash
cd bagimsiz
mkdir -p ../build
python3 -B deliver.py data textures ../build
```

## Vulkan ve shader doğrulaması

Vulkan tekrarı tam araştırma dalındaki C++ kaynaklarını, V3 shader’larını ve derleme araçlarını kullanır. Dağıtılan araştırma arşivi bir ürün derlemesi içermez. Depo kökünden `.github/workflows/sade-v4.yml` içindeki Ubuntu 24.04 hazırlığı ve V3 derleme adımı takip edilir. `tests/ci_vulkan218.sh` ortamı ile `$RUNNER_TEMP/v3` oluştuktan sonra şu komutlar çalışır.

```bash
lab=arastirma/sade-v4/bagimsiz
sha256sum -c arastirma/sade-v4/v3.sha256
bash "$lab/replay.sh" "$RUNNER_TEMP/v3" "$(mktemp -d)"
```

Farklı sürücü veya shader derleyicisiyle bit düzeyinde eşitlik beklenmez. `replay.sh` aynı ortamdaki farkları görünür kılmak için her işi ayrı dosyaya yazar ve `cmp` ile karşılaştırır. Sayısal yöntemi değiştirmeden farklı ortamları değerlendirmek için temiz kopyalar kullan.

`libshaderc.so.1` ve SPIR-V araçlarıyla yerel denetim de tam depoda yapılır.

```bash
lab=arastirma/sade-v4/bagimsiz
GEN=fourth bash "$lab/static.sh" linear axis trim clear neutral luma pulse4 react phase relay prism grain8 veil ray shield quiet4
python3 -B "$lab/cost.py"
```

`clean` olağan denemeyi, `fault` B katkısına kontrollü renk hatası eklenen sürümü gösterir. `perf` optimize edilmiş SPIR-V sayımıdır. Derleyici çıktısından gerçek kartın kare süresi veya giriş gecikmesi çıkarılamaz.

## Kusur denetimi

`python3 -B checks.py` seçilmiş kalite ölçülerinde her adayın gerilediği koşulları listeler. `--require-clean` seçeneğiyle tüm adaylarda gerileme varsa çıkış kodu 1 olur. Mevcut 16 aday bu ek kontrolden geçmiyor. Başka bir adayın bu alt kümeyi geçmesi tek başına yayına yeterli olmaz. Kayıt doğrulama ve ürün kabulü ayrı tutuldu. Sayısal fark karşılaştırmasında 10⁻¹⁰ hesap toleransı kullanıldı, görsel farkın algı eşiği belirlenmedi.

Gri merkezde ham ve yuvarlanmış farklar boundary.py ile ölçülür. greys.py eşdeğer çıkarma sırasını yalnız CPU belleğinde dener. split_test.py ikinci geçmişe tepkinin etkisini 56 eşli koşulda inceler. extra.py aynı seçimi 12 farklı renk ve iki farklı kamera kaymasında, toplam 96 eşli koşulda tekrarlar. Hiçbiri kayıtlı 16 shader’ı değiştirmez.
