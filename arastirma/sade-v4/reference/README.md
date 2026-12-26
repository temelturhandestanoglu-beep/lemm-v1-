# Tek kare referansı · Sade V4

**Bu ölçüm V4’ü sınamıyor.** Mochizuki’nin bir Tomb Raider (2013) sahnesine ait sekiz kayıpsız PNG dosyasını yeniden ölçtüm. Her model için RTX 5090 üzerindeki orijinal NGX çıktısı ile RX 9070 XT üzerindeki aynı model ailesinin standart Linux çıktısı karşılaştırıldı. Small için Mochi 0.0.6-linux-preview ve NGX 310.9.16, Silver için 0.0.2.5 ve NGX 310.8.0 kullanılmış. Tek geçiş, sıfırlanmış geçmiş, hareketsiz kamera. Yeni Windows OPTIMIZED ağları bu deneye dahil değil.

| Model | Boyut | RGB ortalama mutlak farkı | En kötü karo | Yüz çevresi | Koyu ahşap | PSNR |
|---|---:|---:|---:|---:|---:|---:|
| Small | 1080p | 0,576 | 3,396 | 0,837 | 0,460 | 49,15 dB |
| Silver | 1080p | 0,906 | 8,458 | 1,278 | 1,046 | 45,56 dB |
| Small | 1440p | 0,566 | 2,040 | 0,818 | 0,459 | 49,40 dB |
| Silver | 1440p | 0,657 | 5,298 | 1,188 | 0,550 | 47,99 dB |

Farklar 8 bit RGB kodu cinsinden. En kötü karo 3.600 karonun en büyük ortalama mutlak farkını verir. Aynı resmin iki boyutu bağımsız sahneler sayılmaz. Bölge dikdörtgenleri arka plan da içerir. Tek karedeki bu farklar hareket izi ya da gecikme ölçmez. V4 için kabul eşiği olarak kullanılmamalı.

## Tekrar çalıştırma

[Small ölçüm koşulları](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/blob/v0.1.2-alpha-hotfix/docs/ngx-verification/310.9.16/NGX-VERIFICATION.md) · [Silver ölçüm koşulları](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/blob/v0.1.2-alpha-hotfix/docs/ngx-verification/310.8.0/NGX-VERIFICATION.md) · [Deneyde kullanılan PNG dizinleri](https://github.com/Overclockers/DLSSNR-AMD/tree/191b97b54175d50c7ec5992b54322dd3eb0ef8ac/docs/ngx-verification)

Python 3, NumPy ve Pillow gerekir. `REF`, iki sürümün `single-frame-outputs` dizinlerini barındıran `docs/ngx-verification` dizinidir. Dosya içerikleri sabit SHA-256 değerleriyle karşılaştırılır. Girdi resimleri bu depoda yok.

```sh
cd arastirma/sade-v4/reference
python -B test_compare.py -v
python -B compare.py baseline "$REF"
```

[Ölçümler](baseline.json) iki kez aynı çıktı. Sekiz birim testi geçti. Denetimler 24 farklı 1–2 piksellik kaymayı, yanlış sahne, kare, geçmiş, kılavuz, model, ayar, çözünürlük ve geçersiz dosyaları içerir. Yapay veride 3 × 3 bulanıklık, sabit renk kayması ve son eksik karodaki bozulma da ölçüldü.

## Yeni bir eşleşmiş kare çifti

```sh
python -B compare.py pair ref.json aday.json --roi 1120 630 384 216
```

İki JSON belgesi de aynı alanları taşır. Aşağıdaki SHA-256 yer tutucularını gerçek 64 haneli küçük harfli özetlerle değiştirmek gerekir. `png` yolu JSON dosyasına göredir. Yalnız kayıpsız 8 bit RGB SDR kullanılmalı. Boyutlandırma, hizalama ve ton dönüşümü yapılmaz.

```json
{
  "png": "ref.png", "png_sha256": "<çıktı dosyası>", "input_sha256": "<ortak girdi>",
  "scene": "scene-007", "frame": 27, "history": "reset-0/sequence-007",
  "guides": "mv-depth-007", "settings": "profile-007", "family": "Silver",
  "width": 2560, "height": 1440, "stage": "nr", "network": "optimized", "method": "v3-3"
}
```

- `family` alanı Small veya Silver. `network` alanı ngx, standard veya optimized. `method` alanı single, real2, v3-1, v3-2, v3-3, v4-1, v4-2 veya v4-3. `stage` alanı nr veya display.
- Bir seferde ya ağ ya yöntem değişebilir. V3 ve V4 arasında güç aynı kalır. Aktif ağı, fiilî ayarları, kaynak kareyi, önceki girdi dizisini, sıfırlama anını ve kılavuzları yakalama aşamasında doğrulamak gerekir. Betik bu kimlikleri karşılaştırır, doğru yazıldıklarını kanıtlayamaz.
- Her dördüncü pikselden alınan parlaklık örneğinde ±2 piksel içinde bir kaydırma ortalama hatayı hem %20’den hem de 0,5 koddan fazla azaltıyorsa çift reddedilir. Tekrarlı ve düz alanlarda veya daha büyük ve kesirli kaymalarda bu kontrol güvence sağlamaz.
- `bias_rgb` aday eksi referanstır. `mae_rg_bg` kırmızı ve mavinin yeşile göre farkındaki mutlak hatadır. `luma_edge_ratio` yatay ve dikey ortalama mutlak parlaklık geçişleri toplamının aday/referans oranıdır. Bu oran tek başına doğal ayrıntı ile gürültüyü ayıramaz. `edge_error` fark görüntüsündeki aynı geçiş toplamıdır. Birebir eşitlikte PSNR, düz referansta ayrıntı oranı JSON’da null olur.

## Hareketli kayıt özeti

[Silver](https://github.com/Overclockers/DLSSNR-AMD/blob/191b97b54175d50c7ec5992b54322dd3eb0ef8ac/docs/ngx-verification/310.8.0/moving-sequence-results.json) ve [Small](https://github.com/Overclockers/DLSSNR-AMD/blob/191b97b54175d50c7ec5992b54322dd3eb0ef8ac/docs/ngx-verification/310.9.16/moving-sequence-results.json) için yayımlanan sayısal özetleri [moving.py](moving.py) ile denetledim. İki dosyayı bu sırayla komuta verin. [24 dizinin](moving.json) her biri on kare. Dört koşul ve üç çözünürlük var. 24'ünde de son karenin PSNR değeri ilkinden daha yüksek. Başlangıçtan sona fark Silver’da 0,84–3,88 dB, Small’da 1,89–3,92 dB. Her karede iyileşme anlamına gelmez. Kayıtlar tek Tomb Raider fotoğrafından üretilmiş kısa sentetik örneklerdir. Kameranın kaydırılması ve fotoğraf üzerinde bir dairenin hareketi kullanılmıştır. Bunlar oyun sırasında yakalanmış hareketli sahneler değildir. Bu sayılar yayıncının ölçümünden hesaplandı. Hareketli kaynakların piksel verisi bulunmadığı için konuma bağlı iz hesabı veya V4 karşılaştırması yapılamaz.

## NVIDIA, tek geçiş, V3 ve V4 birlikte

[quartet.py](quartet.py) bir sıradaki dört görüntünün ortak kaynak ve ayarlarını denetler. Tek geçiş Mochi ile Sade'ler aynı AMD ağı üzerinde olmalı. Her iki Sade yönteminin gücü de aynı olmalı. NVIDIA daima tek değerlendirme hedefidir. Böylece 2,00 ve 3,00 için uzaklık hesaplanırken fazladan güç bir NVIDIA ön ayarı olarak yorumlanmaz.

Her JSON satırı bir kare için yukarıdaki biçimde dört dosyanın yolunu içerir. Bir örnek aşağıdadır.

```json
{"frames":[["n0.json","m0.json","s0.json","v0.json"],["n1.json","m1.json","s1.json","v1.json"]],"roi":[20,40,80,80]}
```

`python -B quartet.py take.json` komutuyla ayrı kayıt başına çalışır. Sıra NGX single, Mochi single, V3, V4 olmalı. Tek çekimde history alanı aynı sıfırlama ve sekans kimliğini taşır. Kaynak ve hareket verisi bir karenin dört eşinde aynı, takip eden karelerde değişebilir. Kesme ve sıfırlamalarda yeni dosya açılır. Kimlikler yakalama kaydından gelmeli. Ekran koordinatlarında art arda iki karenin NVIDIA'ya göre hatalarının değişimi ayrıca raporlanır. Bu, hareket vektörleriyle hizalanmış bir iz ölçümü değildir. `l1_delta_codes` ve `versus_single_codes` sırasıyla V3'e ve tek geçişe göre toplam mutlak kanal hatasının değişimidir. Eksi sonuç hedefe yaklaşmadır. V3'ten iyi bir aday hâlâ tek geçişten uzak olabilir. Bu araç hiçbir görüntüyü iyileştirmez, kaydırmaz veya otomatik olarak kabul etmez.
