# Lemmylevni 1.4.0 x86 host biçimi

x86 DXGI üreticisi BGRA8, RGBA8 veya RGB10A2 biçimini bildirir. x64 host mevcut swapchain tanımını okur ve boyut, biçim veya üretici nesli değiştiğinde istenen boyut ve biçimle `ResizeBuffers` çağırır. Tampon sayısı ve swapchain bayrakları korunur. `GetDesc1` veya `ResizeBuffers` hata verirse `Build` aynı nesil numarasıyla `Failed` döndürür. Mevcut proxy kurtarma yolu hostu yeniden başlatabilir.

Aynı boyut ve biçimde yeni bir üretici nesli, D3D11 köprüsündeki başarılı üretici resize sınırını kullanır. Bu sınır, görünür FG zincirinin tamponları yeniden kullanılsa da o kaynağın geçmişini geçersiz kılar. `Drop` son kabul edilmiş nesli korur. Aynı neslin eşdeğer `Build` isteği ve normal kareler ek resize tetiklemez.

Paylaşılan bellek yolunda dört baytlık texel sırası ve satır verisi korunur. Paylaşılan doku yolunda host kaynak dokunun boyutunu ve biçimini doğrular, ardından aynı biçimdeki arka tampona kopyalar. x86 protokolü aynı kalır. RGB10A2 için protokol kaynak transferini bildirmez.

`OptiScalerDx9Host.exe`, x86 D3D9, DXGI ve OpenGL köprülerinin ortak yardımcı işlemidir. Black Ops II kaydındaki yardımcı işlem adı tek başına oyunun kullandığı grafik API'sini belirlemez.

Doğrulama, üretim kararlarının CPU üzerinde çalıştırıldığı ASan/UBSan regresyonu ve x86 proxy ile x64 host Windows çapraz derlemelerinden oluşur. Windows oyun testi ve fiziksel GPU doğrulaması yapılmadı.
