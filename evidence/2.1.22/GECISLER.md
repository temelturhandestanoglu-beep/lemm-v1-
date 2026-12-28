# 2.1.22 geçiş ve ilk kullanım incelemesi

Karşılaştırma noktası `decfce1`. Gerçek oturumdaki aralık ile yeniden üretilebilen kod hatalarını ayrı değerlendirdik.

## Kayıtlardan elde edilen sınırlar

* Cronos'ta tampon değişimi sonrasında bir NR çağrısında özgün renk kullanıldı. 47 ms içinde tekrar sonuç alındı. XeFG bundan sonra devreden çıktı. En büyük iki çağrı aralığı 3,728 ve 1,434 saniyeydi. Aralıkların uçlarındaki CPU işlem süreleri 3 ms altındaydı. Çağrı gelmeyen süreyi NR, XeFG veya #503 maliyeti olarak yorumlayamayız.
* BioShock'ta aynı model dizinini kullanan iki ayrı işlem hazır duruma ulaştı. Ortak işaret dosyası, hâlâ süren bir işi önceki çökme olarak raporlayabiliyordu.
* DX9 kayıtlarında ilk çağrılarda yaklaşık 190–271 ms CPU süreleri görüldü. Eski koddaki eşzamanlı HLSL derleme işini ayırdık. İşlem süresinin tamamını bu işe bağlayacak bir profil kaydı yok.

## Tekrar üretim ve değişiklikler

| Test | Önce | Düzeltilen davranış |
|---|---|---|
| `build_marker222.py` | İkinci süreç birincinin işaretini eski sayıp silebiliyordu. | PID ve sıra numarasıyla ayrılan işaretlerde sahiplik dosya tanıtıcısıyla korunur. Kapanışta yalnız kendi işareti silinir. Eski boş işaretler uyumlu biçimde toplanır. |
| `nr_overlap222.py` | Yeni kare kontrol edilirken başka iş parçacığında gönderim tamamlanmış olsa da eski durum yüzünden çağrı reddedilebiliyordu. | Farklı kare için kilidi beklemeden tek kez son durumu kontrol et. Hâlâ meşgul, iptal veya geçişteyse özgün rengi koru. |
| `xefg_wake222.py` | Devam isteği kapatmadan sonra kalabiliyordu. Tanılama seçeneklerinden biri her karede SDK'ya gönderiliyor, diğeri bağlamlar arasında paylaşılıyordu. | Kapatınca bekleyen isteği temizle. Her bağlamda sadece değişen değeri gönder. Eksik SDK işlevi, ret ve yeniden oluşturmayı sına. |
| `first_use222.py`, `warm222.cpp` | Dört HLSL kaynağından toplam 12 program ihtiyaç halinde çalışma zamanında derleniyordu. | x64 ürün derlemesine DXBC ekle. D3DCompile ile her programın baytlarını karşılaştır. Kaynak ve gömülü yolları WARP üzerinde sına. PSO ve kaynak oluşturma hâlâ çalışma zamanındadır. |

## Yeni Cronos kaydı nasıl okunur

`LemmyGhost503` yalnız kullanıcı seçeneği açıkken SR ve Present için ayrı sayılır. İlk gözlem, ilk komut, ilk geçmiş kullanımı ve 2048 çağrıda bir özet yazılır. Seçenek kapatıldığında sayaçlar sıfırlanır.

* `calls` filtre aşamasına gelen çağrılar, `depth` derinlik kaynağı olanlar, `eligible` çalışma zamanına istek iletilenler, `silver` çalışma zamanından onay alanlardır.
* `recorded` #503 komutu kaydedilen, `history` geçmiş kullanımına izin verilen, `with_boil` iki filtreyi aynı listede kaydeden çağrıları gösterir. Bunlar GPU tamamlanma veya değişmiş piksel sayıları değildir.
* Aynı kayıt noktası, kamera hareketi, çözünürlük, görüntü modu ve XeFG ayarlarıyla önce iki filtre kapalı, ardından yalnız #503, yalnız Boiling ve ikisi açık kayıtlar karşılaştırılmalı. Derinlik, hareket ve model doğrulanmadan görüntü etkisi çıkarılamaz.

Sade 2.00 kaynakları, gecikme ayarları, XeFG koruma süresi ve mevcut kullanıcı varsayılanları korunur. Bu testler gerçek donanımda takılmanın sona erdiğini veya iz azalmasını göstermez.
