# Hızlı iki geçişte NR sürekliliği

Bu çalışma, 2.1.17 adayındaki doğal DX12 yükseltme öncesi yola uygulanır. Kayıtlı `MochizukiContinuity=false` tercihi korunur. DX9 üzerinden çalışan eski oyunların sunum yolu bu değişikliğin dışındadır.

## Karar

- Hızlı seçeneğin iki yuvası da geçiş karesinde yeniden hesaplanır. Sonraki olağan karelerde sırayla tek yuva güncellenir. Uygun bir çözünürlük değişiminde mevcut ağ ve tamponlar kullanılır. Renk boyutu aynı kalırken hareket alanı değişse bile geçmiş sıfırlanır.
- Önceki işin güncel kareyi başarıyla ürettiği, iş kaydının tamamlandığı ve son çalışan yolun iki yuvalı Interleaved olduğu doğrulanır. Geçerli hareket bilgisi, aynı preset ve iki yuva gerekir. Hareket bilgisi olmadığı için uzamsal yola düşen önceki sonuç kabul edilmez.
- Frame Reuse kapalıyken ya da kaydedilmiş ileri yönlü tercih (1 veya 2) devrede değilken geçiş değerlendirilebilir. Çalışan bir Frame Reuse katmanı veya bu katmana ait kurulum anahtarı varsa koruma reddedilir. Çift yönlü modlar (0 ve 3) açıkken de reddedilir. İki ayrı geçmiş sistemi aynı anda çalıştırılmaz.
- Tam çözünürlükteki son 32 ölçümün her biri için, geçişe girerken iki kat NR süresi ve mevcut emniyet payı kare aralığına sığmalıdır. Bu, sıfırlama yükü için bir tahmindir. Geçiş devam ederken süre yeniden ikiyle çarpılmaz. Normal ve hızlı yöntemlerin zamanlama geçmişi ayrıdır.
- Önceden var olan boyut, hareket alanı, VRAM ve GPU yükü denetimleri korunur. Ek GPU beklemesi veya yeni bir görüntü tamponu eklenmedi. Giriş gecikmesi, kare sınırı, XeFG, VSync ve sunum kuyruğu ayarlarına dokunulmadı.
- İlk onaydan sonra ağ korunamazsa ve aynı kare olağan yolla üretilirse menüdeki süreklilik göstergesinin zaman damgası yenilenmez.

## Doğrulama

Önceki adayın kodunda yeni geçiş, etkin katman ve geçmiş sıfırlama denetimleri ayrı ayrı başarısız oldu. Düzenlemeden sonra şu sınamalar geçti.

| Sınama | Kapsam |
|---|---|
| [continuity_il217.cpp](../../tests/continuity_il217.cpp) | 30 ve 60 kaynak FPS’yi temsil eden saatlerle 24.000 kesit. Yatay, dikey ve iki eksenli değişim, geri dönüş, hazır olmayan ağ, kayıp sonuç ve GPU payı |
| [bridge217.py](../../tests/lemmylevni2/bridge217.py) | 3.200 ayar birleşimi, eski hızlı yöntem değerleri, yöntem değişimi, aşırı yük ve geçersiz girişler |
| [keep217.py](../../tests/lemmylevni2/keep217.py) | Çalışan son yöntemin doğrulanması, geçersiz önceki sonuç, etkin Frame Reuse anahtarı, basınç, zaman çizelgesi ve bir milyon boyut denemesi |
| [reuse217.py](../../tests/lemmylevni2/reuse217.py) | Gerçek ana makine kodunda geçiş, hareket alanı, yöntem ve oyun sıfırlaması. Ayrıca mevcut 28.672 Frame Reuse kaydı, Vulkan çağrı benzetimi |
| [keep217_vk.py](../../tests/lemmylevni2/keep217_vk.py) | Mesa lavapipe üzerinde 18 gerçek Vulkan aktarımı. İki renk biçimi, kenar doldurma ve hareket dönüşümleri. Bu aşamada ağ yerine değişiklik yapmayan bir işlem var |

Önceki 2.1.11, 2.1.12, 2.1.17 ve süreklilik koruması testleri de geçti. Bellek, zaman damgası ve kaynak kare sınamaları (`memory213`, `timing215`, `origin216`) başarılı oldu. CPU süreklilik sınamalarında AddressSanitizer ve UndefinedBehaviorSanitizer etkindi. Ortamın ptrace kısıtı nedeniyle yerel LeakSanitizer kapalıydı.

## Önceki karenin etkisi

[Vulkan karşılaştırmasının](../../tests/fast217.md) yerel bir uzantısında çalışan iki yuva sıfırlandı ve sonuçlar yeni açılan oturumla karşılaştırıldı. Tampon 128 × 72 olarak korundu. Etkin alan 128 × 72, 96 × 72, 128 × 54 ve 112 × 63 seçildi. Dar alanların kenar pikselleri kopyalandı. Her boyut için önceki sahne 1, 2, 5 veya 8 kare sürdü. Deney hem derinlik girdisiyle hem derinliksiz yapıldı. DX12 yükseltme öncesi süreklilik yolunda derinlik girdisi yoktur.

32 koşunun her birinde sıfırlama karesinde iki ağ çağrısı da eski geçmiş olmadan başladı. O kare ve izleyen üç kare boyunca 128 RGB karede karşılaştırılan 3.538.944 baytın tümü eşleşti. Sıfırlamanın bilerek atlandığı sekiz kontrolün tamamında fark yakalandı. İlk çalıştırmada Vulkan doğrulaması, kapatılırken serbest bırakılmayan derinlik görünümleri buldu. Görünümlerin temizlenmesi düzeltildikten sonra Khronos doğrulaması ve eşzamanlama denetimi hatasız geçti.

Bu ek deney lavapipe, üretim SPIR-V programları ve [sentetik ağ işlevi](../../tests/fast217.comp) ile yapıldı. Eğitilmiş ağın kendi geçmişi, fiziksel ekran kartı, oyun içi kare zamanı ve algısal görüntü kalitesi ölçülmedi.
