# Hareketle örneklenen geçmişi alıcı pikselde onarma deneyi

[Önceki müdahale](../stages42/README.md) arka plan ve hareketli nesnenin aynı geçmiş adresini okuyabildiğini gösterdi. Geçmişin tamamına yazmak öndeki nesneyi de değiştiriyor. [Örnekleme kuralı](../posttap42/README.md) görüntüyü okuyacak pikseli ve hareketi kullanıyor. Şerit maskesine, şeritsiz ikize, V3 görüntüsüne ve sahne kimliğine erişimi yok. Bu bir tanı deneyidir. En kötü durumda kaynak seviyesinde ön ve son işlemede toplam 272 ek doku okuması olabilir. Ürün maliyeti sınavını geçtiği varsayılmaz.

[Başlatıcı](pilot.py) yalnız Spar 3,00, Aralık 2,00 ve Chime 1,00 çalıştırır. Her yöntem kendi şeritsiz ikizine sahiptir. Altı blok aynı ağın ağırlıklarını kullansa da her blok başında özellik ve geçmiş yeniden kurulur. İlk karede iki, diğer karelerde bir ağ çağrısı ve bir geçmiş tüketimi şarttır. Her bağımsız süreçten önce ve sonra hem özgün ağ dizini hem de yalnız üç zamansal dosyada farklı olan ayrı dizin doğrulanır. Dosya açma kayıtları yalnız alt sürecin koştuğu aralıkta toplanır. Modülün açılması bir düzeltmenin tetiklendiğini kanıtlamaz.

[Karşılaştırma](compare.py) iki farklı sürecin etkin modül kimliklerini, sayaçlarını ve tüm karelerini eşler. Her gücün özgün V3 görüntüsü ve aynı V4 yönteminin müdahalesiz hâli ayrı gerçek çalıştırıcılardan okunur. Karşılaştırıcı yeni bir ağı çalıştırmaz. Girişlerin, ağırlıkların, sahnelerin ve ölçümlerin eşleşmesi gerekir. Sabit duvar, hareketli nesne, yeni açılan bölge, daha önce açılmış arka plan ve şeritsiz kontrol ayrı tutulur. Geçmiş örneğini değiştirmenin başka yüzeylere maliyetini de ölçer.

Kurulmuş özel sürücü, doğrulama katmanı ve derleme kayıtlarıyla mochi dizininden her ağ için bir defa çalıştırılır. Devam eden veya bitmiş kayıt üzerine yazılmaz. Her güç için ilgili şeritsiz eşler de hazır olmalıdır.

```bash
for model in small silver; do
  python3 -B treatment42/pilot.py "$model" a --execute
  python3 -B treatment42/pilot.py "$model" b --execute
  python3 -B treatment42/pilot.py "$model" verify
  for power in 3 2 1; do
    python3 -B treatment42/compare.py "$model" "$power"
  done
done
```
