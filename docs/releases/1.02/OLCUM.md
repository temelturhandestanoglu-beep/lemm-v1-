# 1.02 ölçüm ve kanıt kapsamı

| Kanıt | Nerede bulunur? | Ne gösterir? |
| --- | --- | --- |
| Temiz kaynak | SOURCE_REVISION.txt, BUILD-INFO.json ve evidence/1.02/source-manifest.json | Git revizyonu, kaynak envanteri ve derlemenin kaynağa bağlanması |
| Windows hedef dosyaları | BUILD-INFO.json ve bileşen makbuzları | x64/x86 dosya kimliği, mimari, export, shader ve derleme girdileri |
| Otomatik regresyonlar | TEST-SONUCLARI.json ve evidence/1.02/cpu/ | Güncel iş akışının her grubu, çıkış kodu ve günlük kimliği |
| Kurulum | ZIP’in yanında teslim edilen delivery-receipt.json | PowerShell kurulum matrisi, yükseltme/geri alma, yeniden uygulama ve x64/x86 kaldırma sonuçları |
| Oyun verisi | Kullanıcının ayrıca aldığı yakalama | Belirli oyun, süreç, sürücü, ayar ve ölçüm aralığındaki sonuç |

Çapraz derleme Linux'ta Windows PE üretir. CPU regresyonlarında gerçek üretim gövdeleri denetimli SDK/işletim sistemi sınırlarıyla çalıştırılır. Yazılımsal Vulkan ölçümü kendi yazılım sürücüsüne aittir. Kurucu testleri sentetik oyun klasörlerine gerçek PowerShell kurulum adımları uygular.

Present çağrısı, sağlayıcıya kabul edilmiş ara kare, kuyruk tamamlanması ve monitörde gösterilen kare ayrı olaylardır. FPS veya görüntü kalitesi karşılaştırması için aynı oyun rotasını, çözünürlüğü, sürücüyü, modeli, geçiş sayısını ve görüntü ayarlarını iki sürümde de kaydedin. Başlangıç ısınması ve ölçüm aralığını belirtin. Harici yakalama için **tanilama/OKU.md** kullanılabilir.
