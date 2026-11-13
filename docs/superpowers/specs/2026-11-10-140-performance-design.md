# Lemmylevni 1.4.0 — görüntüyü değiştirmeyen çalışma azaltımı

## Amaç ve kararlar

Mustafa'nın 1.4.0 talebinin ilk önceliği eski 310.8 / CC_SILVER_AARDWOLD modelini görüntü kaybı olmadan hızlandırmaktır. Taban 1.3.7, commit `7802bba6fe00a0f530d927fc5c1692efcfb26804`.

Kullanıcı uygulama kararlarını ve kapsam içindeki testleri devretmiştir. Kaynak incelemesi sonrasında seçilen yaklaşım, modelin aritmetiğini değiştirmeden tekrar CPU işini ve modelin okumadığı depth transferlerini kaldırmaktır. Bu karar uygulayıcıya aittir; kullanıcı ölçülmüş bir hız oranını onaylamış değildir.

Alternatifler: INT4/FP8, daha küçük çalışma çözünürlüğü ve geçiş atlama çıktı değiştirir, bu hedef için kabul edilmez. Shader füzyonu ve matematiksel yeniden sıralama tam model üzerinde sayısal eşdeğerlik deneyi gerektirir; gerçek 310.8 ağırlığı ve desteklenen fiziksel GPU olmadan kayıpsız diye etkinleştirilmez. Mevcut doğrudan örnekleme/yazma ve pipeline önbelleği yeniden icat edilmez.

## Değişiklikler

1. `nr_runtime.cpp` içindeki `Impl::controls` yalnız kontrol taşıyan dispatch'leri işler. Geçişlerin push blob depoları boyut/geometri sabitken tekrar tahsis edilmez. Her çağrı güncel kontrol değerlerini yeniden çözer; float eşitliği veya padding içeren struct memcmp ile kestirme yapılmaz. Eski ve yeni yolun her dispatch ve geçiş için gönderdiği push baytları eşit olmalıdır. Seed güncellemeleri, son geçiş intensity kuralı ve feature history korunur.
2. D3D12→Vulkan hazırlığında depth kullanımı istenen ayardan değil, `EnsureNetwork` sonrasında seçilmiş gerçek runtime'ın `motion_without_depth()` değerinden belirlenir. Runtime depth okumuyorsa Job depth sıfır olur; buna bağlı mevcut upload ve padding işleri atlanır. Depth kullanan runtime'ın yolu değişmez. Mevcut LmxxfBackend host yolu fi.depth göndermediği ve RenoDX ağ callback'i depth'i temizlediği için bu kazanç yalnız depth sağlayan tam runtime ABI çağrıları/replay için geçerlidir; normal oyun FPS kazancı olarak gösterilmez. Geometry/buffer allocation, ağ anahtarı, dış frame yapısı ve kaynak sahipliği bu değişiklikle yeniden düzenlenmez.

## Bağlayıcı sınırlar

- Model ağırlığı, ağ grafiği, shader aritmetiği, çözünürlük, geçiş sayısı ve görüntü ayarları değiştirilmez.
- Mochizuki tek NR motorudur; 1.3.7 renk koruması ve kurulum davranışı korunur.
- MFG Unlocker 1.7.0.1145, XeFG 1.3.1.78, XeLL 1.3.2.10 ve XeFGFlipQueue=off korunur.
- Eksik gerçek depth veya motion üretilmiş/sahte veriyle doldurulmaz.
- CPU komut/bayt eşdeğerliği GPU çıktı eşdeğerliği veya RX 9070 XT hız ölçümü diye sunulmaz.
- Özellikler oyun adına göre açılmaz; etkileri gerçek veri yolu ve modelin tükettiği kaynaklarla sınırlıdır.
- Dış ABI, 616/624 telemetry okuma desteği ve GPU fence/sahiplik sözleşmeleri korunur.

## Kabul ve kanıt

Üretim helper'ını kullanan C++ test, önceden kaydedilen referans davranışla bütün push baytlarını karşılaştırır: tek/çok geçiş, 1–30 geçiş, intensity >1, ayrı pass kontrolleri, model rebuild/dispatch sayısı değişimi, non-control seed değişimleri. Isınmadan sonra aynı şekil için kontrol depolarında tahsis olmaması ölçülür. CPU mikroölçümü karşılaştırılabilir eski/yeni kodda tekrarlanır; oyun FPS'si diye raporlanmaz.

Depth testi mevcut/eksik yüzey, motion var/yok, gerçek runtime depth açık/kapalı, runtime değişimi ve fallback durumlarını kapsar. Üretim PrepareFrame→Job→kopya→EngineFrame zinciri kaynak denetimiyle doğrulanır. Native testler ve Windows cross-build geçmelidir.

Fiziksel GPU ve gerçek model yoksa tam inference A/B sonucu açık kalır. Ölçülmemiş yüzde kazanç veya bütün oyunlarda kararlılık vaat edilmez.
