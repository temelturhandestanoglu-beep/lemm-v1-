# Daniel NR gönderim yolu

Önceki sürümün gönderilmemiş hazırlık işini çalıştırmama ve iptal edilen
kayıt slotunu serbest sayma düzeltmeleri korunur. Bu sürüm native pre-SR
yolunda değişen gerçek gönderim kuyruğunun öğrenilmesini tamamlar.

Gözlem NR'nin kendi kaynak komut listesine, güncel epoch ve ileri serial
kimliğine bağlıdır. Yalnız aynı cihazdaki DIRECT kuyruk sonraki kare için
aday olabilir. Alakasız listeler, eski gözlemler, farklı cihazlar ve
COMPUTE kuyrukları bu yolla devralınmaz. Uyumsuz mevcut karede yanlış
kuyruğa NR gönderilmez; mevcut güvenli geçiş korunur.

Sonraki karede mevcut yeniden bağlama ve fence/kaynak bırakma kuralları
uygulanır. Auto/Mochizuki tercihi değiştirilmez. Gerçek Daniel modelinin
GPU çıktısı ve oyun içi sonucu **OLCUM.md** kapsamından ayrı kalır.
