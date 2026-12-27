# İlk iki görünür kare • V3 araştırması

Amaç, bir nesnenin arkasında yeni açılan yüzeyi yalnız ilk iki karede onarmak. Ürünleştirilmeyen, kaydedilmiş ağ çıktılarının üzerinde çalışan deneylerdir. Birinci referans V3 2.00. Her güç yalnız kendi V3 karşılığı ile kıyaslanır. V3'ün kodu, ekrandan sonraki geçmişi ve FPS ayarları değişmez. Kaynak [893643c6](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/893643c64a5e2bc5eddf53a68085bb364ae68736).

## Deneyler

- **depth2**. Normal ve tam derinlik hesabının iki bağımsız kaydı alınır. Yeni açılma algılandığında iki kare boyunca tam derinlikli görüntünün o pikselini gösterir. Normal V3 kaydına geri besleme yapılmaz. İki kayıt kullanan bir teşhis deneyidir. Tek ağ çağrısının maliyetini temsil etmez. Ağın kendi içindeki derinlik rejimini değiştirip iki kare sonra eski durumuna döndüren bir uygulama sınanmadı.
- **local2**. Ön plandaki nesne ile açığa çıkan yüzeyin aynı eski adrese yönelmesini, ham renk değişimini ve varsa derinliği kullanır. Yüzeyin sağlam noktalarındaki V3 parlaklık katkısını ağırlıklı medyan ile tahmin eder. Aykırı katkıyı RGB8'de en çok bir kod değiştirir, üç kanala aynı farkı ekler. İnce çizgi ve taşma denetimi vardır. `local2_noz` derinlik kullanmaz.
- **same_surface**. Statik zeminin daha önce görüldüğü iki karenin rengi, hareketi ve derinliği tutarlı ise açılıştan sonra parlaklığı en çok bir kod düzeltir. En çok 12 kare geriye bakar. Bu yöntem için geçmiş maliyeti ayrıca değerlendirilmelidir.
- **V3 ve V3_noz**. Ürün kısıtına sahip derinlikli kontrol ile derinliksiz kontrol. 1.00 ve 2.00'da motor kılavuzu ağa bağlamadığı için aynı kayıt kullanılır. 3.00'da kılavuzsuz kayıt ayrıca alınır.

Hiçbir düzeltici şeritsiz ikizi, gelecek kareyi, sentetik şeridin koordinatını veya hareket hızını girdi olarak almaz. Bu bilgiler yalnız sahne üretimi ve puanlamada kullanılır. Onarılmış çıktı bir sonraki karede girdi olmaz. İlk iki yaştan sonra V3'e dönüş sıçraması, değişen piksel sayısı, yeni renk olayı, yeni hale, kenar kaybı, yönlü ve ters iz ayrı tutulur. Sabit ve hiç kapanmamış alanlarla ön planın korunması zorunludur.

## Yeniden çalıştırma

Debian 13, x86-64. Depo kökünden ve yalnız deney için oluşturulmuş boş, tek kullanımlık bir ortamda çalıştırın. İlk adım paket yükler. Özel Vulkan sürücüsü sistem sürücüsünün yerini almaz.

```bash
set -euo pipefail
d=arastirma/sade-v4/mochi/ilkiki
sha256sum -c arastirma/sade-v4/v3.sha256
lab=$(mktemp -d)
bash "$d/mesa_ci.sh" "$lab" deps
bash "$d/build_net.sh" "$lab"
bash "$d/mesa_ci.sh" "$lab" driver
bash "$d/mesa_ci.sh" "$lab" probe
(cd "$d" && python3 -B -m unittest -v test_alici test_metrics)
for model in small silver; do
  bash "$d/capture.sh" "$lab" "$model"
  mv "$lab/clips" "$lab/$model"
  python3 -B "$d/analyze.py" "$lab/$model" --out "$lab/$model.json"
done
```

[İlk kayıt koşusu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52131778678). Sürücü ve eğitimli ağ çalıştırıcısı, bu dalın dayandığı [laboratuvar kaynaklarından](../README.md) derlenir. 2.1.19 arşiv kimliği, ilgili tek ağırlık, 133 ortak dosya ve V3 shader çifti doğrulanır. Her ağ için 14 blok ve iki bağımsız süreç vardır. Blok başına sekiz kare, dokuz ağ değerlendirmesi ve yedi geçmiş okuması beklenir. Her güçte hareketli kayıt ve şeritsiz ikiz vardır. İlk kare iki çağrı, sonraki kareler birer çağrı alır. Tekrarlar aynı çıktıyı vermedikçe puanlama yapılmaz.

Önceden kaydedilmiş çıktılardan yeniden puanlamak için arşivi açıp `python3 -B analyze.py AÇILAN_DİZİN --out yeni.json` kullanılabilir. İlgili modelin iki süreç kaydı, günlükleri ve ilk sürecin RGBA dosyaları gerekir. Ham kayıtlar kısa süreli Actions çıktısıdır. Sonuç dosyalarında kaynak ve çıkış kimlikleri vardır. Yeni koşunun birincil referansı daima kendi V3 kontrolüdür. `prior.json` aynı temel kayıttaki [önceki deneylerden](../SONUC-42.md) alınan mevcut dosya özetlerini ayrıca karşılaştırır.

## Sınırlar

Bu, 320 × 320 çözünürlükteki kısa, yapay hareket dizisidir. Aynı sahne içinde ilk iki karede 27.976 ve altı yaşta 58.104 piksel-kare ölçülür. Bir halo sayımı bir insanın ekranda gördüğü ayrı bir kusur sayılmaz. Başarı için tek bir ortalamanın düşmesi yetmez. Özellikle V3 2.00'ın korunması, ters iz, yeni hale ve kenar kaybı önemlidir. Fiziksel RX 9070 XT, oyun, NVIDIA, XeMFG ve zamanlama sınavları bu çalışmanın dışındadır.

