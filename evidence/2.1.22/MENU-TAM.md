# 2.1.22 tam paket için menü ve kayıt denetimleri

Kaynak başlangıcı d0cff7863364c86dece00a3cd44921d6da5492aa. Bu bölüm CPU üzerinde üretim işlevlerinden alınan sonuçları kapsar. Grafik sürücüsü, oyun penceresi, gerçek kare, hareketin GPU kopyası ve gecikme ölçümleri ayrı kanıt gerektirir.

## Önce ve sonra

| Denetim | Başlangıç | Düzeltmeden sonra |
|---|---|---|
| OpenFGUiRecompose ve OpenFGFinalImage için auto, false, true | 4/6 | 6/6 |
| Eksik anahtar dahil çapraz kayıtlar ve iki bağımsız oturum zorlaması | Açıkça kapatılan tercih kayboluyordu | 64/64 disk turu |
| FG seçicisi, 5 API, 8 giriş, 6 çıkış, 16 yardımcı süreç ve son görüntü durumu, iki uyarı değeri | 7.680 durum grubunda 7.680 yan etki | 30.720 çizimde 0 beklenmedik değişiklik |
| NvngxFG ve OpenFG, sağlayıcı otomatik | Nukems, yeniden başlatma uyarısı | OpenFG, uyarı yok |
| NVIDIA otomatik sağlayıcı | Oturum kararı kalıcı seçime dönüşüyordu | Otomatik kalır, elle seçilen Nukems de korunur |
| Oyun pozlamasına geçiş | Ön işleme kapandı | Yalnız pozlama değişir |
| Oran çatışması ve düzenleme | 42 başarısız denetim | 0 |
| Sade 2,00 → Ekstrapolasyon 2,60 → Sade | Sade 2,60 | Kayıt ve yeniden okuma sonrasında Sade 2,00 ve Ekstrapolasyon 2,60 |

FG başlangıcında yüklenen profil ve menü önizlemesi aynı OpenFG::Resolve kararını kullanır. Son görüntü için gerekli geçici yönlendirme çalışma durumuna uygulanır. Bir DLL yüklenemediğinde FG_Hooks ve sağlayıcı geri dönüşü kendi oturum kararını vermeye devam eder. FG sayfası sürücü başlatmaz, çıkış yazmaz ve seçilmemiş bir sağlayıcıyı kalıcılaştırmaz. Seçiciyi düzenlemek bir sonraki başlatma için tercih oluşturur. Streamline’ın desteklenmeyen gerçek DLSSG için kullanıcıyı uyarıp yedek sağlayıcıyı kaydederek kapandığı eski kurtarma yolu korunur.

## Ayarlar ve uyumluluk

- Temel görünümde gerçek geçişler, Sade ve Ekstrapolasyon bulunur. Gelişmiş bir yöntem çalışıyorsa adı dördüncü seçenek olarak kalır. Başka bir gelişmiş yöntemi Gelişmiş görünümden seçin. Eski MochizukiRenoFastMethod değeri bir seçim oluşturmaz.
- İlk düzenlemeye kadar iki yöntem eski MochizukiRenoFastStrength değerini paylaşır. Düzenleme ile [DlssNr] altında MochizukiRenoSadeStrength ve MochizukiRenoExtrapolationStrength yazılır. Aralık 1,00–3,00’dır. Geçersiz sonlu olmayan değer için 2,00 kullanılır. Eski anahtarda etkin değer kalır. Ortak güce dön düğmesiyle son etkin gücü iki yöntemde de kullanıp kaydedin. Ayrı anahtarlar kaldırılır. NR sayfasını sıfırlamak ikisini de temizler.
- Gerçek geçişler altında düzenlenecek geçişi seçmek geçiş sayısını değiştirmez. 2, 3 ve 4+ grupları ayrı saklanır. İlk geçişi izlerken yalnız aktarım, renk, yoğunluk ve izleme kutusu düzenlenir.
- Hale koruması sırasıyla Kapalı, Parlak, Çift taraflı ve Çift taraflı + gerektiğinde Parlak seçimlerini LemmyGuardHalo ve LemmyDualHalo çiftinde 00, 10, 01 ve 11 olarak saklar. Dış filtrenin atlanması motorun kabul ettiği ayarlara bağlıdır. Sade’nin kenar kuralı ve elle konmuş daha sıkı sınırlar korunur.
- Zamansal bölümde geçmiş gücünü sıfıra indirmek ağın geçmişi okumasını durdurmaz. Görünüm sabitlemesi önceliklidir. Elle seçilen ayrıntı kararlılığı otomatik ayardan önce gelir. Yükseltme sonrasında otomatik kararlılık için doğrulanmış hareket gerekir. Boiling, #503 ve Sabitleyici bağımsız kalır.
- NR sayfasındaki HUD ayarları gerçek kareyi koruma, F5 sabit hareketi, 32 bit XeFG oturum katmanı ve OpenFG birleştirmesini ayırır. Hareket onarımı bağlantısı FG sayfasını açar. Onarım seçimi Gelişmiş görünümde bulunur. Hareket kaynağı seçilen addan çıkarılmaz, yayımlanan son görüntü durumundan okunur.
- Ön işleme anahtarı ve pozlama seçicisi her iki görünümde aynı işlevi kullanır. Kapalıyken saklı ayarlar etkinleşmez. Özel EV, eğri, kontrast, doygunluk ve ters dönüşüm ayarları korunur.
- UP sayfası çakışan eski profillerde alt sınırı karşılayan tek oranı, aksi halde etkin kalite oranını kullanır. Yalnız kullanıcı seçim yaptığında iki anahtar yeniden yazılır. Oyun çizimi, doğrulanmış NR modeli boyutu ve son çıktı ayrı gösterilir.

## Tekrar üretim

external/simpleini alt modülüyle depo kökünde çalıştırın.

~~~sh
python3 -B tests/lemmylevni2/menu_round222.py
python3 -B tests/lemmylevni2/menu_routes222.py
python3 -B tests/lemmylevni2/nr_menu218.py
python3 -B tests/lemmylevni2/profile218.py
python3 -B tests/lemmylevni2/profile221.py
python3 -B tests/lemmylevni2/fast_controls217.py
python3 -B tests/lemmylevni2/rdna4_219.py
python3 -B tests/lemmylevni2/rdna4_modes219.py
python3 -B tests/lemmylevni2/menu_pages.py
python3 -B tests/lemmylevni2/menu_tr210.py
python3 -B tools/i18n/i18n.py check
~~~

Windows geliştirici komut isteminde cl.exe ve aynı SimpleIni başlığıyla çalıştırın.

~~~powershell
python -X utf8 -B tests\lemmylevni2\menu_round222.py
~~~

Linux koşusunda 100 başlangıçtan 700 yöntem seçimi, yedi sağlayıcı tercihi, 27 geçiş alanı ve üç kayıt turu geçti. Menü olayları testinde 33.683 denetim, 1.024 süreklilik ve 120 Frame Reuse bileşimi geçti. profile221.py dört hale tercihini, canlı ayarın reddini, kısa ABI’yi, katkısız durumları ve 32 uygunluk bileşimini sınar. profile218.py 4.608 kayıt ve 420 ek hızlı profil turunu doğruladı. Altı sayfanın 96 dağıtım bileşimi denetlendi. Bu test gerçek sayfa yönlendiricisini ve taklit çizim işlevlerini kullanır. Gerçek Windows oyununda bütün sayfaların tıklamasız çizildiği, küçük pencerede okunabilirlik ve klavye kullanımı bu CPU sonuçlarından çıkarılamaz. Windows kaydı için CI sonucuna bakın.
