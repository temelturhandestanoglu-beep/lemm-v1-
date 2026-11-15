# Bağımsız kaynak incelemesi
İncelenen aralık: 9705b5cfbc1436a79e9d1df24f0ab2f193dbbe4c..90a7b032593917a953639bfc1b886cde2016bdc0.
Geliştirme kaynak checkpoint'i için uygun; üretim/oynanabilir entegrasyon değil.
Critical: yok. Important: bilinen Windows max makrosu; düzeltildi ve NOMINMAX olmadan Windows nesnesi yeniden derlendi.
Minor: plan maddeleri teslimde güncellenecek.
İnceleyen normal ve ASan/UBSan test ikililerini ayrıca çalıştırdı: 17/17 +17/17.
Native/Unknown, izin geçersizliği, kaynak boyut/biçim/device, gerçek GetDesc/GetDevice,
MV ölçeği, ters/sonsuz depth, geç commit, SDK hata reset'i ve XeMFG koruması incelendi.
Kapsam dışında değerlendirilenler: renderer algılama ve gerçek metadata üretimi; context oluşturma;
COM/GPU ömrü; bariyer/fence; context işlerinin sıralanması; gönderim/sunum; oyun ölçümleri.
Karar: Bu sınırlar kabul ediliyor çünkü bu teslim yalnız kaynak kayıt yardımcısıdır, otomatik
etkinleştirme veya çalışan oyun FSR iddiası yoktur. Entegrasyon öncesinde hepsi zorunludur.
