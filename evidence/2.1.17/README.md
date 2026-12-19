# Lemmylevni 2.1.17 · Tam kurulum doğrulaması

20 Aralık 2026 · [Kaynak `4b7007508`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4b70075082a1e4716c539b0d56aac73edeeb8408) · [İş akışı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620) · [2.1.16 ile değişiklikler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/1a44bfe290282808d79ccdfa20b86d04b3a36e81...4b70075082a1e4716c539b0d56aac73edeeb8408) · [Kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/4b70075082a1e4716c539b0d56aac73edeeb8408/lemmylevni/OKU.md)

[2.1.16](../2.1.16/README.md) gerçek oyun referansıdır. 2.1.17 grafik testlerinde WARP ve lavapipe kullanıldı. RX 9070 XT üzerinde yeni oyun oturumu yok. FPS, ayrıntı kaybı, takılma oranı ve tuştan ekrana gecikme konusunda fiziksel ölçüm yapılmadı.

## Doğrulanan değişiklikler

- Yerel DX12’de yükseltmeden önce NR, görüntü ve hareket alanını ayrı doğrular. FFX’te etkin çıktı ile en büyük ayrılmış boyut ayrıştırılır. Geçersiz renk alanında oyunun görüntüsü, geçersiz harekette uygun uzamsal yol korunur.
- Uygun yatay ve dikey sahne kırpmaları ile orantılı küçülmede hazır ağ tekrar kullanılabilir. İki eksenli küçülme 30 saniye sürerse normal dinamik çözünürlük yönetimi devralır. Ani hız değişiminde karar için yeni kararlı örnekler gerekir.
- Frame Reuse’un tek yönlü 1 ve 2 modlarında uygun mevcut aşama korunur. Bölünmüş yol tek ağ geçişi gerektirir. Interleaved ve çift yönlü modlar koruma dışında kalır. Geçişte geçmiş sıfırlanır. Geçersiz iş, eski görüntü ve sonuçsuz geçiş yeni bir koruma kararını başlatamaz.
- Bellek uygunsa sık kullanılan tek yedek için üst sınır 200 MiB’den 256 MiB’ye çıkabilir. Gerektiğinde tamamlanmış yedek bırakılır ve bütçe yeniden okunur. Desteklenen Windows yolunda etkin mod korumaları için PSO hazırlığı arka planda çalışır. Oyunun shader arşivini derlemez.
- Yeni profillerde seçenek otomatik. 2.1.16 profilinde kayıtlı `false` korunur. Seçenek Insert → NR → Gelişmiş → Performans ve gelişmiş → Otomatik NR süreklilik koruması altında. XeFG, gecikme, VSync, kuyruk, FPS sınırı ve çarpan ayarları değişmedi.

## Test sonuçları

Dokuz iş başarılı oldu. 2.468 kurulum dosyasından 2.455’i aynı kaldı. Üç FG ve gecikme kitaplığı ile 2.088 NR dosyası 2.1.16 ile birebir eşleşti. OpenFG ve OpenSR aynı kaynaklardan yeniden derlendi ve ikililerinin baytları farklı. Eski dal için ayrılan ayrı kaynak işi bu dalda uygulanmıyor. Mochizuki çalışma zamanı Windows derlemesinde üretiliyor.

| Kontrol | Sonuç |
|---|---|
| [Süreklilik ve bellek](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979100047) | 3.200 köprü ayar birleşimi, 100.000 karışık geçiş ve 30/60/100 Hz kalıcı küçülme kontrolü geçti. 107 dosya için 2.1.16 karşılaştırması yalnız süreklilik varsayılanı, açıklaması ve sürüm yazılarına izin veriyor. |
| [Vulkan ve kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979100175) | Bir milyon tampon sınırı örneği ve 28.672 Frame Reuse kaydı geçti. lavapipe üzerinde iki biçimde 18 renk ve hareket aktarımı denendi. Bu kopyalama testinde yapay ağ işlemi kullanıldı. |
| [Windows beklemeleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979100084) | DX12 gözlem aracı ve WARP bekleme kontrolleri geçti. |
| [Hareket ve ön hazırlık](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979099934) | PSO hazırlığı açık ve kapalıyken 50 FP16 görüntü ve 20 HUD maskesi birebir aynı. DRS karşılaştırması 2.1.16 kaynağını kullandı. |
| [1440p](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979100187) ve [4K](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979100101) | WARP sahne ve renk kontrolleri geçti. |
| [Windows x64](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979099969) ve [OpenFG ve OpenSR](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155979099715) | İkili dosyalar aynı kaynak çalışmasından alındı. |
| [Tam kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854620/job/155983709870) | 32 ve 64 bit kurulum, yükseltme, onarım ve kaldırma kontrolleri geçti. Kasten bozulmuş 14 örnek reddedildi. |

Yerelde 52 grup yeniden geçti. Bunlara ek olarak 6 milyon dinamik çözünürlük karesi, 10 milyon rastgele tampon değişimi, 4.096 eşzamanlı PSO devir denemesi ve hızlandırılmış 30 günlük bellek senaryosu çalıştı. 2.592.000 geçişte 720 bütçe daralması ve 720 tahliye görüldü. Yerel C++ testlerinde ptrace kısıtından dolayı sızıntı denetimi kapalıydı. GitHub’da aynı istisna kullanılmadı.

## Ne kadar fayda ölçüldü?

2.1.16 Cronos günlüğünün 75 kaydı ve 74 aralığı kullanıldı. Gerçek kaydın 1708×960 renk ve 2560×1440 hareket düzeni, eski ve yeni bellek politikalarında ikişer tahsis ve 73 yeniden kullanım verdi. Daha yüksek çözünürlük için aynı sıra benzetildi. 2560×1440 renk ve 3840×2160 hareket örneğinde tahsis sayısı 38’den 2’ye düştü. Renk ve hareketin ikisi de doğal 4K olduğunda bellek sınırı yedeklemeye izin vermedi. Bu tablo FPS kazancı ölçmez.

[Uygulama koşulları ve önceki testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/4b70075082a1e4716c539b0d56aac73edeeb8408/evidence/2.1.17/README.md)

## Teslim edilen arşiv

- `Lemmylevni-2.1.17-Tam-Kurulum.zip` · 416.322.054 bayt
- Teslim kopyasının SHA-256 değeri `ff9a3e267cbc0c1e58fbed3f09cd652811ac8c47fe6c27995784681a48579941`
- Windows test ZIP’inin SHA-256 değeri `D1C21C3287DFC9A22BCA2C7AEB799BF4938D8460E0D82E8933D6E697C0D69DA1`
- Her iki paketteki `SHA256SUMS.txt` özeti `b8fa2df8bdd2f7ee40eb118ca685844dcdbb317c868a5930260582edcd2b06b9`

ZIP arşivleri oluşturma zamanı gibi üst veriler içerir. Dosya listesinin ve 1.604 içerik dosyasının özetlerinin yer aldığı bildirim iki arşivde de birebir aynı. Teslim kopyası doğrulanan işin iki derleme çıktısından ve 2.1.16 ile aynı özete sahip iki Mochizuki modelinden oluşturuldu. 1.605 kayıt için ad, CRC ve içerik denetimi geçti. Bu kayıt GitHub sürüm etiketinden bağımsızdır.

Ayrı [biçim denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50547854617) 2.1.16 ile aynı 62 dosyada, dosya başına aynı sayıda toplam 19.823 bildirimle başarısız. Değişen C++ satırları ek biçim bildirimi üretmedi.
