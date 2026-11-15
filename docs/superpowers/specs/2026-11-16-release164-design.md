# Lemmylevni 1.6.4 — çalışan R4'ten tam ana paket

## Yetki ve hedef

Mustafa, gerçek RX 9070 XT / Black Flag kaydında olumlu sonuç veren R4'ün 1.6.4 tam ana paket olarak teslimini ve uygun küçük iyileştirmelerin incelenmesini istedi. Bu istek mevcut kurucu, kaynak ve kanıtlarla teslimi kapsar; yeni bir tasarım onayı gerektiren belirsiz ürün tercihi yoktur. Yerel paket hazırlanır ve özel teslim bağlantıları paylaşılır. GitHub'a yazma veya genel yayımlama yapılmaz.

## Seçilen yaklaşım ve sınır

Üç yol değerlendirildi: yalnız yeniden adlandırılmış yama; tam paket ile sınırlı tanılama düzeltmeleri; yeni performans/FG algoritması. Tam paket ve somut tanılama düzeltmeleri seçildi. Yama tam kurulum isteğini karşılamaz; yeni GPU algoritması henüz çalışan davranışa ölçülmemiş risk ekler.

Üretim tabanı `d3781a9bcb0c06c8ba1c35e5ee193f5a52d73b84`. F5 kurtarma shader'ı, reset politikası, NR model seçimi/ağırlıkları, gerçek geçiş sayısı, XeFG/ANR davranışı ve varsayılanları korunur. R4'ün gerçek oyun kanıtı tarihsel kanıt olarak tutulur; yeni 1.6.4 ikilileri fiziksel oyunda sınanmış gibi sunulmaz.

## İki somut iyileştirme

1. Optimize klasik FP8 çalışma zamanı yanlışlıkla `kind=4` (INT4) bildiriyor. Üretici kimlik ataması optimize klasik ağı mevcut `CLASSIC=2` ailesinde bildirecek; gerçek INT4 dalı 4 kalacak. ABI yerleşimi ve ağ seçimi değişmeyecek. Model SHA/pin/yardımcı ağırlık doğrulaması gevşetilmeyecek.
2. `SONUC.txt` XeFG SDK hata ve uyarı sayılarını ayrıca yazacak. JSON alanları, özgün InvalidMotion, onarım sayaçları, bilinmeyen gruplar ve temiz test kabulü korunacak.

## Tam paket ve köken

Paket sürümü `1.6.4`, derleme kimliği `R1`, ürün etiketi `1.6.4-lemmylevni`. Upstream dosya sürümü 10.0.0.1 değişmez. Doğrulanmış R3 tam paket tabandır; R3 geçmişi `Tarihsel/1.6.3` altında korunur. R3'ün 1.6.2 geri yükleme öyküsü yeni kaynak kimliği gibi yeniden adlandırılmaz.

Altı bileşen aynı son temiz commit'ten yeniden derlenir: çekirdek, x64 host, üç x86 proxy ve Mochizuki NR runtime. Runtime için mevcut MSVC/clang çapraz derleme tarifi kullanılır; ağ/ACO/RenoDX/model varlıkları ve ANR B18 seti sabit baytlarıyla kalır. İki eksik yardımcı shader'ın mevcut hash doğrulamalı retained-header yolu açıkça kaydedilir.

NR derleme raporu tam kaynak snapshot'ı, önce/sonra eşitlik, tarif karması, temiz altı birim derlemesi ve DLL kimliği sunar. Paketleyici `--nr-runtime-build` girdisini zorunlu tutar ve diğer beş bileşenle aynı commit, x64 mimari ve mevcut export sözleşmesini doğrular. Eski runtime'ın kaynağı yeni derlemeye yanlışlıkla mal edilmez.

## Kurulum kabulü

Mevcut kurucunun standart yaşam döngüsü sınanır. Ek zorunlu durum: R3 kurulur, yalnız çekirdek gerçek R4 DLL'iyle değiştirilir, eski makbuzlar korunur, 1.6.4'e yükseltilir ve geri alma gerçek R4 baytlarını geri getirmelidir. INI, ANR INI ve kullanıcı dosyaları yükseltme/geri almada korunur. Kaldırmanın mevcut ilk kurulum snapshot'ı politikası değiştirilmez.

## Teslim ve dürüst ölçüm

Tam ana ZIP, tam kaynak ZIP, test kanıtları ZIP, Türkçe rapor ve SHA256SUMS teslim edilir. Mevcut zorunlu yayın kontrolleri, R4 onarım/yazılım Vulkan kontrolleri, yeni model türü regresyonu ve kurucu matrisi son kaynakta çalışır. Tüm dosyalar ve arşivler doğrulanır. Yeni sürümün oyunda FPS kazancı, sıfır ghosting veya tüm oyunlarda kusursuzluk iddia edilmez.
