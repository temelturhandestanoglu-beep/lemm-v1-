# Lemmylevni 2.3.7 doğrulama kayıtları

`TEST-SONUCLARI.json` ve `evidence/2.3.7/cpu`, paket kaynağında yürütülen CPU
iş akışının komutlarını, kayıtlarını ve sonuçlarını içerir. Yedi ürün
derlemesinin makbuzları ve tam kaynak dosya envanteri
`evidence/2.3.7` altındadır.

Dış teslim makbuzu, tam kurulum arşivinin ve çalıştırılan PowerShell işlemlerinin
SHA-256 kimliğini bağlar. Matris sentetik oyun EXE'leriyle kurulum, yükseltme,
onarım, geri alma, kaldırma ve bozuk paket reddini sınar. Etkin Daniel profilli
2.3.6 kurulumundan güncelleme ayrıca x64 ve x86 yollarında sınanır.
Daniel ayar düzeltmesinde mevcut özgün 2.3.7'den aynı sürüme güncelleme/geri
alma, ayrı `settings-upgrade-receipt.json` kayıtlarıyla x64 ve x86 için bağlanır.

## Daniel ayar iletiminin doğrulaması

`test_daniel_nr_live_menu`, gerçek ImGui kontrollerini, gerçek Config seçenek
tipini, tam DanielRuntime gövdesini ve gerçek dosya yazımını kullanır. Özgün
2.3.7'de dört kontrol Config'i değiştirdiği hâlde private INI eski değerde
kalmıştır. Düzeltilen yolda kalite/geçiş/yapı/ton, sürgü bırakma, değişmeyen
menü çizimi, başarısız yazma/yeniden deneme ve eski değere geri dönme sınanır.
Ek iki vaka, sürgü tutulurken menünün gizlenmesini ve gizli yazma hatasından
sonra yeniden açılan menüdeki tekrar deneme düğmesini kapsar. Üretimdeki
görünmez menü dalı, ImGui karesi başlatılmadan çalıştırılır; kısayolun Windows
mesaj yönlendirmesi bu CPU testinin kapsamında değildir.
Win32 yükleyici ve vendor host kontrollü sınırlardır; test GPU/model yürütmez.
Yeni regresyon mevcut CPU iş akışının Daniel ayar grubuna kayıtlıdır.

Exact hostun sunumdan başlayan INI yenileme yolu ayrıca statik incelendi.
Kaynakta `docs/superpowers/evidence/2026-11-24-daniel-live-settings` bu
incelemeyi ve RED/GREEN kayıtlarını taşır. Güncel teslimin test sonucu,
kendi kaynak kimliğine bağlı makbuzudur; aşağıdaki eski Windows çalıştırması
bu ayar değişikliğinin yeni bir fiziksel GPU testi değildir.

Windows CI kanıtı ve fiziksel oyun veya GPU sonuçları farklı kapsamlardır.
`KNOWN-LIMITATIONS.md` kanıtın kapsamını açıklar.

Hedefli eski oyun FSR testleri sorgu/dispatch ayrımı, kaynak durumları, eksik
rehber heap'i, kapatma/açma, meşgul kuyrukta ayar gözlemi ve renk biçimi dönüşünü
kapsar. DXVK yükleme bayrakları ve DX9 başarısız adaptör/çıkış sorguları ayrıca
çalıştırılır. CPU sınırları test sağlayıcılarıyla modellenir.

## Özgün 2.3.7 FSR Windows kanıtı

Native Windows kaynak karşılaştırmasının girişleri ve günlükleri özel depodaki
`work/v237-legacy-fsr-warp-20261124` dalında/Actions kayıtlarındadır. Özgün
`b5159982` ürünün makbuzu ve kanıt arşivi test edilen ilgili kaynak baytlarını
o ürün kaynağına bağlar. Tarihsel başarısız kurulum veya önceki dokuz vakalı sonuç, sonraki on
vakalı çalıştırmanın yerine başarı olarak kullanılmaz.

Özgün native kaynak çalışması: [45307396095](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45307396095).
Özgün 2.3.6 kaynakta beklenen renk-durumu hatası görüldü; düzeltilmiş
`1aa44266` Stage/runtime kaynağı on senaryoyu, D3D12 debug layer ve piksel
readback kontrollerini geçti. Bu kaynağın ilgili baytları özgün 2.3.7 paket
kaynağıyla karşılaştırılarak o teslimin kanıt arşivine bağlandı.
