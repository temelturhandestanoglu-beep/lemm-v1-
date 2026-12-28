# Lemmylevni 2.1.22 çalışma dalı

Taban [2.1.21](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9532cdcd5d791e10b106ff6b1c886a3a044bd35a). Yalnız `work/lemmylevni-2.1.22` üzerinde test. Kurulum ZIP’i CI doğrulaması içindir. Yayım ve etiket üretilmez.

## Kaynaklar ve kapsam

- [Çalışma zamanları](RUNTIME.md) OpenNR 1.0.0, OpenSR 0.1.6 ve OpenFG 0.1.5 kimliklerini, lisansları, AMD uyumluluğunu ve yerel Vulkan yolunu kapsar. [Kararlılık](KARARLILIK.md) açılış, aygıt kaybı, günlük ve yığın çalışmasını açıklar.
- [Janblade başvuru kaydı](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass/tree/9947f0b532a5b78ec2145d617aff97de6cc37a75) topluca taşınmadı. [#496](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass/commit/8ac0b2e743ff7860220d0443aa62646aa907fc53) yalnız en az hedefli dinamik XeFG seçiminde uyarlandı. [#502](JANBLADE-502.md) araştırması ayrı tutuldu. [İlk ölçümlerden](DENEYLER.md) sonra [Boiling Filter](BOILING-FILTER.md) ve [Silver Optimized için #503](GHOST-503.md) ayrı seçenekler olarak eklendi. İkisi de varsayılan olarak kapalıdır.
- [XeFG sahne değişimi duyarlılığı](XEFG-SAHNE.md) son kullanıcı onayıyla yalnız Gelişmiş menüye eklendi. Otomatik seçimde eşik yazılmaz. Elle seçilen değer sonraki başarılı XeFG oluşturmasında kullanılır.
- [Sahne ölçümü ve çizgi](OLCUM.md) kapalı başlar. [Temizlik ve yükseltme](TEMIZLIK.md) iki kurulum mimarisinde dosya sahipliğini, korunanları ve boyutları ayırır. Önceki sürümlerdeki #500, #501, FFX liste ve kullanıcı DLL denetimlerini yeniden uygulamadık.

## Yerel kabul

1. 2.1.21 ve aday CPU seçicilerinin 1.080 koşusunda 1.044 iz eşit. Hedef modundaki 90 senaryodan 60'ı 3× seviyesine çıktı. Önceki 36 takılmanın tamamı düzeldi. 120 Hz ve 116 FPS hedefinde beklemenin yarısı görünürken 10,6047 saniyede 3× ve 35,1297 saniyede 2× görüldü. Ağır yükte 15 dakikada dört deneme, dalgalı yükte yedi yükseliş ve altı düşüş var. Yeni uyku, sunum beklemesi ve 1× zorlaması yok.
2. `run.py` 36/36, `visual220.py` 277, `baseline217.py` 109, `smooth_lock.py` 142 dosya kontrolünü geçti. İncelenen farklar satır düzeyinde ters uygulanır. `retry222.py` izinsiz süre değişikliklerini reddeder. `latency219` için answer ve two olumsuz kontrolleri beklenen şekilde başarısız oldu. Sade shader, Silver modeli, renk ve gecikme tercihlerinde yeni ayar yoktur.
3. İki Türkçe hata kaynağı düzeltildi. Özet ve yol ayrıştırıcısı ile eski OPTISCALER öneki kültürden bağımsızdır. Windows PowerShell denetimleri tüm pakette Türkçe ve İngilizce doğrulama, x86 DX9 CoDWaW örneği, x86 DXGI / OpenGL, x64, model onarımı, kaldırma ve 2.1.19/20/21 geçişlerini kapsar. Geçmiş ZIP’ler tam SHA-256 ile kontrol edilir.
4. Sonuçlar aynı Git kaydındaki iki iş akışıyla eşleştirilmelidir. Birim, yazılımsal GPU ve gerçek kart düzeyleri ayrı tutulur. Gerçek RX 9070 XT, kullanıcının NVIDIA ağırlıkları ve oyun görüntüsü bu düzenekte yoktur. Cronos'taki önceki 3,00 ölçümü 2,00 tabanı olarak alınamaz.
