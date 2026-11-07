# NR görüntü ve oyun kabulü

Bu dosya uygulanacak gerçek oyun denemesini tarif eder. Bu teslimin Linux
CPU, shader derleme, Windows çapraz derleme ve kurulum dosya testleri gerçek
RX 9070 XT görüntü kabulü yerine geçmez. Aşağıdaki kayıtlar **henüz alınmadı**.

## Sabit koşullar

Oyun sürümü, sürücü, Windows sürümü, çözünürlük, render ölçeği, sahne/kamera,
Mochizuki modeli ve dosya özeti, NR çözünürlüğü, istenen ve hazırlanmış geçiş,
Fast hedefi, FP8/INT4, pozlama kaynağı, SDR kodlaması, temporal/koruma seçenekleri
aynı kalmalı. Karakter, ten, saç ve görünüm modları üç durumda da aynı olmalı.
Film dâhil bütün LUT katmanları kapalı olmalı. Yeni özellik için yerel DX12
Present yolu seçilmiş ve güncel NR işi hazırlanmış olmalı; API adı tek başına
uygun yolun çalıştığının kanıtı değildir.

| Durum | NR | Kaynak ayrıntısını koru | XeMFG |
|---|---|---|---|
| A — oyun tabanı | Gerçekten kapalı | Kapalı | Kapalı |
| B — önceki NR | Açık | Kapalı | Kapalı |
| C — yeni kompozisyon | B ile aynı | Açık; güç kaydedilir | Kapalı |

Model katkısı sıfır olan görüntü A yerine kullanılmamalı; ağ çalışmaya devam
edebilir. **Model Sonucunu Göster** ham model tensörü değildir ve B/C yerine
geçmez. Aynı olmayan video kareleri birebir piksel karşılaştırması sayılmamalı.

## Sabit kare ve hareket

| İnceleme | Aranacak sonuç | Kayıt |
|---|---|---|
| Yüz/ten | Göz, dudak ve ten ayrıntısında kararlılık; doku veya gürültü artışı | Aynı kare ve kırpma |
| Materyal | Ten, kumaş, taş, metal ayrımının korunması | Aynı ışık ve pozlama |
| İnce doku/kenar | Saç, tel, bitki, yazı ve çapraz kenarda aşırı düzeltme | Yakın/uzak plan |
| Parlak/siyah uç | Kararma, renk kayması, kesilme, bozuk değer | İç/dış ortam ve parlak yansıma |
| Kamera hareketi | Titreşim, ghosting, kenar sürüklenmesi | A/B/C için eşlenmiş kısa kayıt |
| Yüz hareketi | Yüzün kareler arası görünüm değişkenliği | Aynı hareket dizisi |
| Yeni açılan alan | Önceki alanın izi, geç toparlanma | Kamera dönüşü, örtülme |
| Sahne geçişi | Eski görüntü taşınması, geçerli işe dönme | Kesim ve yükleme ekranı |

Görünür fark, tercih edilen kalite ve hareket tutarlılığı ayrı değerlendirilir.
Yeni kompozisyon geçmiş görüntü kullanmaz; bu, bütün NR zincirinin zamansal
olarak doğrulandığı veya kaynak gürültüsünü artırmayacağı anlamına gelmez.

## Stabilite ve birlikte çalışma

Önce yalnız NR ile; seçenek aç/kapat, pencere/çözünürlük değişimi, Alt-Tab,
model/FP8/INT4/Fast/geçiş değişimi, oyun kapatma/yeniden açma denenmeli.
Bekleyen GPU işi ve aygıt kaybında yanlış çıktı yayımlanmaması, takılma/çökme
ve kaynak birikimi gözlenmeli. Aygıt kaybı kontrollü bir test ortamında ayrı
ele alınmalı; normal görüntü denemesine başarı varsayımı olarak eklenmemeli.

Ardından NR + XeMFG regresyonu ayrı çalıştırılmalı. İstenen, SDK tarafından
kabul edilen, üretilen ve sunulan kareler aynı kavram değildir. 2×–6× ve
dinamik MFG tercihi korunmalı; yalnız XeMFG seçimi NR modeli gerektirmemeli.
Farklı MFG çarpanlarıyla alınan iki sonuç NR performans karşılaştırması sayılmaz.

FPS, GPU süreleri, VRAM ve gecikme ancak aynı koşullu gerçek ölçüm varsa
raporlanmalı. `record_all()` ağ örneği bütün NR/RenoDX/LUT/köprü/sunum zincirinin
veya giriş gecikmesinin toplamı değildir. Yaklaşık 250 ms panel yenileme
düzeni örneklerin aynı kare/bağlam/modelden geldiğini tek başına kanıtlamaz.
Eksik değerler **Ölçülemedi** veya **Doğrulanamadı** olarak kalmalı.

## Kabul kaydı

Her denemede BUILD-INFO kaynak ve ikili kimlikleri, ayar dosyaları, oyun/sürücü
sürümü, sahne adı, A/B/C görüntü veya kayıt dosyaları ve gözlenen hata yazılmalı.
Çökme kaydı veya tanılama ZIP'i varsa eklenmeli. Bu dosyanın doldurulmamış
olması, mühendislik testlerini geçersiz kılmaz; gerçek görüntü ve hedef donanım
kabulünün açık kaldığını gösterir.
