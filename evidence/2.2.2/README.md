# Lemmylevni 2.2.2

Temel sürüm [2.2.1](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/f17dd898831cc2cecc59f5cb239c76c3a0a3420b). Bu sürüm Cronos profilindeki seçim engelini ve gereksiz işlem tekrarlarını ele alıyor. Kullanılan oyun profilleri sentetik test girdileriyle temsil edildi. Kişisel günlükler pakete veya kaynak ağacına eklenmedi.

## Değişiklikler ve denetimler

| Konu | Davranış | Denetim |
|---|---|---|
| Cronos ve AMD MFG | DX12’de AMD açıkça seçilip kaydedilince giriş Upscaler ve kare üretimi açık olarak kaydedilir. Vazgeçme önceki girişi korur. Özel AMD sağlayıcısı standart FSR FG hazırlığından bağımsız denenir. | cronos222, menu221, provider221 |
| F5 başlangıcı | F5 seçiliyse hazırlık arka planda başlar. Geçişte çalışan FidelityFX sürer. Soğuk başlangıçta hazırlık süresince geçersiz hareket temizlenir. | f5perf222, warm217 |
| NR beklemeleri | Aynı kuyruğu iki defa bekleme kaldırıldı. Tamamlanmış Vulkan işi durum sorgusuyla geçilir. Bekleyen iş ve hata yolları korunur. | nrperf222, nr_fence |
| XeFG çarpanı | Sabit çarpan değişiminde sağlayıcının kabulü beklenir. Menünün fazladan kapatıp açması kaldırıldı. | xeswitch222, xefg_rejection |
| F5 kare maliyeti | Hareket alanının tamamı yazılıyorsa önceki temizleme atlanır. Geçersiz karede sıfırlama sürer. | f5perf222, tests/motion/f5_warp.py |
| NR geçmişi | Sadece bir sonraki hazırlığa kadar geçerli olan başarılı sıfırlama birleştirilir. Yeni kesimler ve hata sonrası tekrarlar korunur. | nrperf222, history217 |
| AMD MFG sayaçları | İstenen, sıraya giren ve DXGI tarafından kabul edilen kareler ile başarısız ve atlanan sunumlar ayrılır. | amdperf222, tools/amd-mfg/check_windows.py |
| Sürüm karşılaştırması | Aynı girdilerle iki sürümdeki gerçek kod bölümleri ayrı derlenir. | compare222, [ölçümler ve sınırlar](performans.md) |

## Korunan davranış

XeFG çekirdeği, gecikme yönetimi, kare zamanlaması, model seçimi, 2,00 görüntü ayarları ve görüntü işleme programları değişmedi. pins221, 2.2.2 için gözden geçirilmiş satırları geçici Git dizininde geri alıp 2.2.1 OptiScaler ağacının tamamını ve daha eski 17 referansı karşılaştırır. smooth_lock ve baseline217 eski referansları da denetler.

## Cronos

Oyun içindeki yükselticiyi açıp oyunun kendi kare üretimini kapatın. **Insert → FG → AMD MFG** seçimini kaydedin ve oyunu tamamen yeniden başlatın. AMD MFG etkin görünmeli. Log açıksa LemmyAMD222 satırlarındaki first_ok ve extra_ok değerleri, ara karelerin sunum API’sinden başarılı dönüş aldığını gösterir. Tek başına seçili çarpan veya sıraya alınan kare sayısı bunu doğrulamaz.

Fiziksel RX 9070 XT üzerinde Cronos oturumu, monitöre ulaşan kareler, gerçek FPS farkı, görüntü kalitesi ve giriş gecikmesi ölçülmedi. Yazılım testleri bu ölçümlerin yerini tutmaz.
