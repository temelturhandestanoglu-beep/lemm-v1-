# Etkin ayarlar

[Çalışma dizini](README.md) · [INI ve çalışma alanları](AYARLAR.tsv) · [Kontroller](KONTROLLER.tsv)

NR, UP, FG, IMG, UI ve ADV aynı salt okunur özeti açar. Temel görünüm ağ, FG yolu ve engelleri bildirir. Başlığı açınca son NR işlemi, geçerli boyut ve nesil, FG girişi, çıkış, ayar yetkisi, gecikme yöntemi ve sınırlayıcı hedefi görünür. Gelişmiş görünümde alan adıyla arayın. Altı satırlık sayfalarda tercihin ardından oturum isteği ve kaynağı gelir. Tercih, kullanıcının kalıcı ayar için seçtiği değerdir. Son değişiklik kaydedilene kadar diskteki dosya farklı olabilir. Oturum zorlaması bu değeri değiştirmez. Dosya yolları olduğu gibi gösterilmez.

## Ne doğrulanabilir?

- Etkin ağ ve yöntem, sürümlü Mochizuki bilgisinin güncel örneğinden gelir. Başarısız, eksik, henüz hazırlanmakta olan veya süresi geçmiş bir örnek kabul sayılmaz. ACO isteği ve gerçekten çalışan ACO ağı ayrıdır. Standart ağın alt tipi için geri bildirim yoksa alt tip çıkarılmaz.
- Son karedeki gerçek derinlik, hareket, #503 isteği, kabul, komut kaydı ve geçmiş ayrı bilgiler. Birden fazla engel birlikte gösterilir. Sahne sıfırlaması, boyut değişimi ya da çalışma zamanı değişiminde nesil yenilenir. Yeni D3D12 çağrısı, kaynak veya eşitleme noktası kurulmaz. Üretici yalnız talep olduğunda beklemeden yazmayı dener. Menü en erken 200 ms sonra yeni örnek ister. Bir saniyelik eski örnek kullanılmaz. Ağ bilgisi mevcut 500 ms yoklamasından gelir. Ağ örneğinin kare sayacı ile anlık NR işleminin kendi numarası ayrıdır.
- Onaylı Sade sırasında Frame Reuse tercihi saklanır. Çift yönlü modun DX12 sürekliliğini engellemesi motorun ReuseAllowed kararına bağlıdır. Kişi işleminin kullanılabilirliği gerçek yardımcı sürece bağlıdır. Ayrıntı ve yeniden kontrol NR sayfasındadır.
- FG giriş ve çıkış adı oturumun yönlendirmesidir. Nvngx sağlayıcısı ayrı okunur. OpenFG çalışma zamanı örneğin 1440 satır üstünde A yerine C kullandığını kendi durumunda bildirir. Yükseltmesiz NR ayarı XeFG için son görüntü hareketinin kaynağını etkiler. NR kapansa bile FG hareket isteyebilir.
- 144 hedef ile 120 genel sınır aynı ekranda ayrı alanlardır. Geçerli sınır kararı FrameLimit::targetFps üzerinden gelir. Yalnız doğrulanmış Nvngx OpenFG üretimi canlı gerçek hızı gösterir. Diğer yollarda son tamamlanmış sahne ölçümü ayrı etiketlenir. Hedeften ve sunum sayısından gerçek FPS çıkarılmaz.
- Tekil seçenek için geri bildirim yoksa genel sonuç doğrulanmadı olarak kalır. Aranabilir envanter ve otomatik sınıflama, her gizli donanım kararını ölçemez. Çalışma zamanından değer gelmeyen ayarların etkinliğini kullanıcı seçimiyle eşitlemiyoruz.

## Denetim

`inventory_status222.py --write` kök şablonu, paket eklerini, okuma, yazma, silme, geriye uyumluluk, 109 RenoDX makrosunu, menü çağrılarını ve sürümlü tüketicileri tarar. İlk inceleme 520 ve 751 değerlerini veriyordu. Şimdi kökte 459, paket şablonunda 519 anahtar var. Girdisi kullanılmayan ManualInputPolling çıkarıldı. Bölüm ve anahtarın birlikte, büyük harfe duyarsız sayıldığı birleşimde eski ve yalnız silinen anahtarlar dahil 757 kayıt, Config tarafında 758 alan, 722 fiziksel kontrol çağrısı ve 108 makro bağı bulunur. Tek anahtar birden fazla alanla ilişkili olabildiğinden sayılar birebir eşleşmez. Bilinmeyen örnek bir kutu testte reddedilir. Kaynak değişmiş ve dökümler yenilenmemişse CI durur.

`status222.py` gerçek Dear ImGui ve menü kaynağını denetimli motor cevaplarıyla çalıştırır. 308 piksel genişlik, 1 ve 1,75 ölçek, klavye, Türkçe ve İngilizce, geçici açık ve kayıtlı kapalı, ağ geri dönüşü, 144/120, 74,5 test verisi, kayıp hareket ve derinlik, Sade, ACO, OpenFG A/C ve 50.000 eşzamanlı yazma ve okuma girişimini kapsar. `menu_pages.py` altı sayfayı 96 durumda çağırır. Gerçek Windows yazı tipi ve oyun içi görüntü testi ayrı doğrulamadır.

## Windows başlığı

[0d9d80e7 Windows derlemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52401406482/job/162090523310) C2062 ile durdu. Windows SDK `small` adını `char` olarak açıyor. Aynı makro ile hata yerelde tekrarlandı. Geri bildirim alanının adı `smallOptimized` oldu. `status222.py` aynı makroyla tekrar derleyerek her iki dili ve gerçek menü işlevini sınar. Ağ ve ayar seçimi değişmedi.

[37f3e528 hareket denetiminde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52402324772/job/162093634089) 2.1.13 ile karşılaştırılan kılavuz testinde oluşturulan C++ dosyası `ResetSize` işlevini alıyor, yeni durum bildirimini içermiyordu. Oluşturulmuş kodda eksik bağımlılık tekrarlandı. Şimdi başlık ekleniyor ve kılavuz testi her boyut sıfırlamasında neslin tam bir defa değiştiğini ayrıca doğruluyor. Ürün kodu bu düzeltmede değişmedi.
