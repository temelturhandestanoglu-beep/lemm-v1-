# Sade 3,00 • Geçmiş ne zaman güvenilir?

**Önce iki soruyu ayrı ölçmek gerekiyor.** Geçen kareden taşınan katkı hâlâ aynı yüzeye mi ait? Yeni ölçüm doğru olsa bile, iki katkıdan üretilen görüntüde ne kadar renk değişimine yol açıyor? Birinci sorunun yanıtı ikinciyi belirlemiyor.

## NVIDIA’nın açıkladığı davranış

[NVIDIA Research, *DLSS 5 — Generative Neural Rendering*](https://research.nvidia.com/labs/adlr/DLSS5/) güncel görüntüyü, oyun motorunun hareket vektörlerini, önceki karelerden taşınan durumu ve sanat yönetimi ayarlarını çıkarım girdileri arasında sayıyor. [Teknik raporun ilk sayfasında](https://research.nvidia.com/labs/adlr/files/DLSS5_Report.pdf#page=1) bu bilgilerle eğitimde kullanılan ek sahne özellikleri ayrı tanımlanıyor. [Geliştirici açıklamasındaki](https://developer.nvidia.com/blog/whats-new-for-game-developers-dlss-5-with-3d-guided-neural-rendering-nvidia-ace-updates-and-new-rtx-kit-capabilities/) her giriş karesine bir çıktı ilkesi, geçmiş kullanımıyla uyumlu. Aynı yazı yapı ve ton yoğunluğunun ayrı ayrı ayarlanabildiğini belirtiyor.

Sade’nin 3,00 ayarıyla bu kontroller arasında doğrulanmış bir eşleme yok. [Sabit görüntü deneyindeki](STILLS.md) N1 ve N3, kaydedilmiş birinci ve üçüncü değerlendirmeleri ifade ediyor. Üçüncü çıktıya daha düşük hata, tek bir NVIDIA çağrısına veya aynı hareketli sahnedeki davranışa eşdeğerliği göstermiyor.

## Geçmişi doğrulamak

Lei Yang, Shiqiu Liu ve Marco Salvi, [*A Survey of Temporal Antialiasing Techniques*](https://doi.org/10.1111/cgf.14018), *Computer Graphics Forum* 39(2), 607–621, 2020. Bu hakemli derleme, örnek biriktirmeyi ve geçmişi doğrulamayı iki ayrı işlem olarak inceliyor. [Yazarların metninde](https://research.nvidia.com/labs/rtr/publication/yang2020survey/) tartışılan temel sorun, hatalı geçmişi korurken iz bırakmak ile geçerli geçmişi fazla hızlı reddederken kararlılığı kaybetmek arasındaki denge. Sade’de bu etkileri ayırmak için yeni açılan alanın ilk üç karesindeki iz, değişmeyen yüzeydeki renk adımı ve aynı konuma dönüş hatası ayrı ölçülmeli.

AMD’nin açık kaynaklı **FidelityFX FSR 2.2.1** uygulamasında [hareket vektörü örnek konumunu belirliyor](https://github.com/GPUOpen-Effects/FidelityFX-FSR2/blob/v2.2.1/src/ffx-fsr2-api/shaders/ffx_fsr2_reproject.h#L99-L110). [Derinlik karşılaştırması](https://github.com/GPUOpen-Effects/FidelityFX-FSR2/blob/v2.2.1/src/ffx-fsr2-api/shaders/ffx_fsr2_depth_clip.h#L27-L65) yeni görünen yüzeyleri ayırt etmeye yardım ediyor. [Geçmiş ağırlığı](https://github.com/GPUOpen-Effects/FidelityFX-FSR2/blob/v2.2.1/src/ffx-fsr2-api/shaders/ffx_fsr2_accumulate.h#L124-L134) ekran dışına çıkma, derinlik uyuşmazlığı ve içerik değişimine göre azalıyor. Bu örnek, hareket telafisi ile örneğin geçerliliği için farklı kanıtlar kullanmanın gerekçesini gösteriyor. FSR’nin biriktirdiği renk geçmişi ve Sade’nin dönüşümlü yenilenen iki ağ katkısı farklı veriler. Eşiklerin doğrudan taşınması için dayanak yok.

## Odak için sınanabilir öneri

[Ortak hesapta](../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L743-L767) yenilenen katkı kendi taşınmış geçmişiyle karşılaştırılabiliyor. Bu iki değerin uyuşması, öteki katkının doğru yüzeye ait olduğunu kanıtlamıyor. Özellikle birinci katkı hatalı taşındığında ikinci ölçüm zaten hatalı girdiden üretilmiş olabilir.

Aynı bağımsız 3,00 hesabını önce güncel çiftle, sonra yalnız yenilenen katkıyı kendi geçmişiyle değiştirerek değerlendirmek bu duyarlılığı ölçebilir. İkinci sonuç varsayımsal bir karşılaştırmadır. Önceki ekranda ne gösterildiğini vermez. Güven kaybı ve yeni açılma sırasında eski katkının etkisini ayrıca sınamak gerekir. [Çizgi](TRANSFER.md) ve [çapraz açılma](BLIND-RESULT.md) örnekleri daha önce görüldü. Yeni bir yöntem için ayrıca ayrılmış hareket dizileri, eşlenmiş oyun kayıtları ve donanım zamanlaması gerekir.
