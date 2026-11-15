# Lemmylevni 1.6.0

1. Oyunu ve varsa açık OptiScaler penceresini kapat. ZIP’in tamamını bir klasöre çıkar.
2. `Lemmylevni-1.6.0` klasöründeki `KUR.bat` dosyasını çalıştır. Call of Duty 2 veya Black Ops II için kullandığın oyun EXE’sini seç. Mevcut 1.5.9 kurulumunu yükseltiyorsan mevcut modla devam et.
3. Oyunu aç. OptiScaler menüsünde **Kare üretimi motoru** altında **Apex Neural Rendering FG - OptiScaler girişiyle (her oyun)** düğmesine bir kez bas. Oyuna dönünce **Şu an çalışan** satırında **ANR FG (Apex Neural Rendering FG, OptiScaler girişi)** görünürse geçiş etkinleşmiştir. Aynı bölümdeki **XeMFG'ye dön** düğmesi önceki motoru seçer.

Call of Duty 2’de ANR’ye geçince aynı oyun karesinin iki kez işlenmesine yol açan köprü durumu düzeltildi.

Bu güncelleme 32 bit oyun köprüsündeki XeMFG → ANR seçimini düzeltir. Eski sürümün bu köprü için kaydettiği uyumsuz ANR girişini, seçilmiş sağlayıcı kuruluysa açılışta düzeltir. Geçiş için gereken nvngx_dlss.dll dosyasını mevcut motoru durdurmadan önce kontrol eder.

Önceki kurulum sürümüne dönmek için oyunu kapatıp `GERI-AL.bat` dosyasını çalıştır. Eşleşen kaynaklar ayrı Lemmylevni-1.6.0-Kaynak.zip arşivindedir. Geçiş testlerinin kapsamı `OLCUM.md`, otomatik test sonuçları `TEST-SONUCLARI.json` içindedir.

Bu sürüm 1.5.9.1 kaynak adayındaki ANR geçiş düzeltmelerini içerir. Windows x64 çekirdeği 1.6.0 sürüm kimliğiyle derlenir. RX 9070 XT üzerinde 1.6.0 ile oyun içi FPS, ghosting ve giriş gecikmesi ölçümü yapılmadı.
