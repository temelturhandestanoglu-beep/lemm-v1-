# Lemmylevni 2.3.7 doğrulama kayıtları

`TEST-SONUCLARI.json` ve `evidence/2.3.7/cpu`, paket kaynağında yürütülen CPU
iş akışının komutlarını, kayıtlarını ve sonuçlarını içerir. Yedi ürün
derlemesinin makbuzları ve tam kaynak dosya envanteri
`evidence/2.3.7` altındadır.

Dış teslim makbuzu, tam kurulum arşivinin ve çalıştırılan PowerShell işlemlerinin
SHA-256 kimliğini bağlar. Matris sentetik oyun EXE'leriyle kurulum, yükseltme,
onarım, geri alma, kaldırma ve bozuk paket reddini sınar. Etkin Daniel profilli
2.3.6 kurulumundan güncelleme ayrıca x64 ve x86 yollarında sınanır.

Windows CI kanıtı ve fiziksel oyun veya GPU sonuçları farklı kapsamlardır.
`KNOWN-LIMITATIONS.md` kanıtın kapsamını açıklar.

Hedefli eski oyun FSR testleri sorgu/dispatch ayrımı, kaynak durumları, eksik
rehber heap'i, kapatma/açma, meşgul kuyrukta ayar gözlemi ve renk biçimi dönüşünü
kapsar. DXVK yükleme bayrakları ve DX9 başarısız adaptör/çıkış sorguları ayrıca
çalıştırılır. CPU sınırları test sağlayıcılarıyla modellenir.

Native Windows kaynak karşılaştırmasının girişleri ve günlükleri özel depodaki
`work/v237-legacy-fsr-warp-20261124` dalında/Actions kayıtlarındadır. Güncel
ürün makbuzu ve kanıt arşivi test edilen ilgili kaynak baytlarını ürün kaynağına
bağlar. Tarihsel başarısız kurulum veya önceki dokuz vakalı sonuç, sonraki on
vakalı çalıştırmanın yerine başarı olarak kullanılmaz.

Son native kaynak çalışması: [45307396095](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45307396095).
Özgün 2.3.6 kaynakta beklenen renk-durumu hatası görüldü; düzeltilmiş
`1aa44266` Stage/runtime kaynağı on senaryoyu, D3D12 debug layer ve piksel
readback kontrollerini geçti. Bu kaynağın ilgili baytları son paket kaynağıyla
karşılaştırılarak kanıt arşivine bağlanır.
