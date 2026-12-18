# Lemmylevni: bir sonraki adımda gerçekten kayda değer olanlar (19 Aralık 2026)

Dayanak: 18 Aralık oyun günlükleri (World at War, Cronos, Call of Duty 2, Space Marine), 2.1.16 renk araştırması (`renk/seviye-esleme/`), performans araştırması (`performans/`), 17 Aralık yol haritası, `work/latency-212` dalı ve OpenNR Discord konuşması (19 Aralık). Mustafa'nın öncelikleri: stabilite önce; eski oyunlarda siyah seviyesi ve renk sadakati; FG açıkken düşük gecikme; görüntü kalitesinden ödün yok; çözünürlük düşürme yok.

## Özet

Ağın kendisini hızlandırmaktan kayda değer bir şey çıkmaz: verim donanım tepesinin yarısına yakın, kayıpsız pay %3–8. OpenNR geliştiricisi de aynı yerde duruyor ("doğruluktan ödün vermeden ağda pek kalmadı"). Lemmylevni'nin fark yaratabileceği yer ağın etrafındaki kendi katmanları: siyah/renk koruması, eski oyun köprüsünün gecikmesi ve kararlılık. Bunların hiçbirine bugün gerçek veriyle karar verilemiyor. Bir sonraki sürümün asıl işi bu veriyi tek bir oyun oturumunda toplamak.

## Öncelik sırası

### 1. Kare çifti kaydı ve ton eğrisi satırı (renk için ölçüm)
- Bir tuşla aynı anın üç karesi PNG olarak: oyunun karesi, ham NR cevabı (korumadan önce), ekrana giden. 8-bit SDR yolunda koruma zaten ikisini girdi olarak alıyor.
- LemmySDR'ye görüntüsüz bir satır: kaynak parlaklığına göre 16 dilimde NR ve çıkış ortalaması, dilim başına doygunluk oranı (her 30 sn). Normal oynayıştan oyun başına ton eğrisi verir.
- Neden: renk işinin önündeki tek engel kanıt. Bu karelerle mevcut koruma, daha güçlü siyah ayarı ve seviye eşleme burada, GPU'suz, gerçek NR çıktısı üzerinde ölçülür (`koruma_ref.py`, `seviye-esleme/sim.py`).
- Görüntüye etkisi yok. Emek küçük–orta.

### 2. Siyah koruması neden yarım kalıyor: tasarım gereği
- `GoruntuKoruma.h` (bayrak 512): düzeltme = min(farkın %72'si, tavan) × destek. Tavan 5 kod ve kaynak 18–60 kod arasında sıfıra iner; destek yalnız düz bölgelerde (3×3 aralık 12 kodun altında tam, 36'nın üstünde sıfır) ve 7 kodluk ayrıntı vetosuyla.
- World at War'da 8 kodluk taban düşüşünün ~5'inin geri gelip ~3'ünün kalması bunun sonucu. Dokulu koyu bölgeler daha az düzeltiliyor.
- Öneri: "Siyah koruma gücü: Normal / Güçlü" (Güçlü: daha yüksek tavan ve oran). Varsayılan Normal (bugünkü). Önce 1. maddedeki gerçek karelerde lekelenme ve bant açısından sınanır.
- Emek küçük.

### 3. Ton gücü ayarı (seviye eşleme), kanıt gelirse
- Call of Duty 2 ve Space Marine'de NR orta tonları koyulaştırıyor ve rengi %14–22 solduruyor. Mevcut koruma orta tonlara dokunmuyor. Seviye eşleme simülasyonda orta tonu −4,0 → −0,5, doygunluğu −%18,7 → −%1,4 getiriyor, NR ayrıntısının %92–96'sını koruyor.
- "Düzelt" değil "seç" olarak: NR'nin ton etkisinin ne kadarı kalsın (%0–100). NR'nin görünür etkisinin önemli bir kısmı tonun kendisi olabilir (Discord'daki "renk filtresi" yorumu); tamamen silmek NR'yi "bir şey yapmıyor" gibi gösterebilir. Varsayılan %100 (bugünkü).
- Düzeltme: 2.1.16 kararında görünürlük eşiği normal oynayışa göre konmuştu. Mustafa farkı NR'yi açıp kapatarak görüyor; o ölçütle CoD2 orta tonları (−4,6 ΔL*) ve WaW siyah tabanı (−2,3 ΔL*) görünür. Asıl engel kanıt ve %4–8 ayrıntı kaybıydı; ikisi de 1. maddeyle ölçülür.

### 4. Frame Reuse açıkken siyah koruması sessizce kapanıyor
- Space Marine: hale ve adaptif siyah açık görünüyor ama Frame Reuse çıktıyı geciktirebildiği için atlanıyor; ekrana giden = ham NR (menüde yalnız ipucu metni var).
- Kısa vadede: menüde ve günlükte açık durum satırı ("Siyah/hale koruması şu an devre dışı: Frame Reuse"). Uzun vadede: korumayı gecikmeli kareye, o karenin kendi kaynağıyla uygulamak (orta emek).
- XeFG açık oyunlarda (WaW, CoD2) bidirectional Frame Reuse çalışmadığı için onları etkilemiyor.

### 5. Eski DX9 oyunlarında gecikme: önce aşama kaydı
- WaW ve CoD2 düz D3D9: kare her karede GPU → sistem belleği → GPU (iki işlemci kopyası, oyunun iş parçacığı GPU'yu bekliyor). Hiç ölçülmedi.
- `work/latency-212` (94 commit, son 12 Aralık, 2.1.2 tabanlı, oyunda denenmedi) içinde "Aşama kaydı" var: 32 bit vekil ve 64 bit host'ta QPC damgaları (yakalama, gönderim, giriş sorgusu, NR, XeFG sunumu), CSV. Yalnız kayıt kısmı 2.1.15'e taşınmalı; giriş beklemesi (E4) ve VRR denemesi değil.
- Sonra, ölçüme göre: kopyasız DX9 aktarımı ve ağ için ayrı compute kuyruğu (`performans/README.md` 2. ve 3. madde).
- DX9 host temiz kapanmıyor, oturum sonu sayaçları yazılmıyor → periyodik özet satırı.

### 6. Black Ops II
- Ana oyunlardan biri; 2.x serisinde hiç günlüğü yok. Yeni özellik sürümünden önce 2.1.15 ile bir BO2 oturumu. Kod gerekmez.

## Şimdilik yapılmamalı
- Ağ çekirdeklerini hızlandırmak: %3–8, her deneme Mustafa'nın kartında.
- DXCGC / SM 6.10 Linear Algebra: mochi Vulkan + ACO ile çalışıyor; uygulanmaz.
- Kendi NR ağı: mochi NVIDIA'ya en yakın (49–53 dB); OpenNR de kendi runtime'ını yazmıyor.
- int4 katman seviyeleri: 1440p'de ~0,9 ms; mochi'nin ölçümüne göre int4 görüntüyü ortalama %0,6–0,8 koyulaştırıyor, siyah hedefine ters.
- Çözünürlük düşürme (Mustafa'nın kuralı). Başka kullanıcıların "FPS neredeyse düşmüyor" demesinin sebebi NR'yi düşük render çözünürlüğünde çalıştırmaları.
- D3D12 passthrough (0,2–0,4 ms), yalnız Cronos'a özel iş, OpenNR'nin yeni DLSS-FG portu: izlenecek; kaynağı, lisansı ve AMD maliyeti bilinmiyor.

## Önerilen sıra
1. Bir sonraki sürüm, yeni görüntü özelliği yok, kapalıyken çıktı 2.1.15 ile bit bit aynı: 1 (kare çifti kaydı + ton eğrisi satırı), 4'ün durum satırı, 5'in aşama kaydı ve DX9 periyodik özeti.
2. Mustafa'nın tek oturumu: WaW, CoD2, BO2; her birinde normal oynayış, 3–4 kare çifti, aşama kaydı açık.
3. Ona göre: renk sürümü (2 ve/veya 3) ve gecikme sürümü (kopyasız aktarım / compute kuyruğu).

## Beklentiler
- FPS: CoD2'de değişmez (XeFG 2× ile 72 tavanı), WaW en fazla ~70,5 → 72. Bu ekosistemde büyük FPS artışları görüntüyü değiştiren seçeneklerden gelir.
- Görünür kazanç adayları: WaW siyah tabanı ve CoD2 orta tonları; gerçek karede kanıtlanırsa.
- Gecikme: ölçülmeden rakam verilmez. DX9 aktarımı makul bir aday.
