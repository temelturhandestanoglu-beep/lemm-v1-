# Duruştan sonra aynı faz ve karşı faz

Dönen bir kamera aynı görüntüyü tekrar gösterebilir. O karede hangi katkının hesaplandığı farklıysa iki eş görüntü karşılaştırılırken iki etki birlikte değişir. Biri önceki karelerden kalan gözlemler, diğeri güncel katkının hangi girişte ölçüldüğüdür.

## İki açık kaynaktan çıkan sınama soruları

Ebelin, Nilsson, Salvi, Spjut ve Akenine-Möller’in NVIDIA Research’teki [Temporally Dense Ray Tracing](https://research.nvidia.com/publication/tdrt) çalışması, HPG 2019. Çalışmada uzamsal örnekler daha sık zamansal güncellemelerle değiş tokuş ediliyor. Bir karoda piksellerin hangi sırayla güncellendiği uzamsal ve zamansal örnekleme hatasını etkiliyor. Sade’de piksel sırasını değiştirmiyoruz. Buradaki ilgili soru, aynı girişe farklı bir güncelleme fazında dönüldüğünde görülen hata. Makaledeki hız hedefini, algı sonuçlarını veya algoritmayı Sade’ye atfetmiyoruz.

GPUOpen’ın açık [FidelityFX FSR2 birikim kodunda](https://github.com/GPUOpen-Effects/FidelityFX-FSR2/blob/master/src/ffx-fsr2-api/shaders/ffx_fsr2_accumulate.h#L136-L188) incelenen dosyanın Git nesne numarası `7bd5892cb90f26e2c408ed6742d58f2ab725f6de`. Yeniden izdüşürülen parlaklık geçmişi örneklenmeden önce derinlik kesmesi, birikim maskesi, parlaklık farkı ve yeni örnek durumu denetleniyor. Sonraki hesap, en yakın geçmişe göre farkı, aynı işaretli daha eski farklarla karşılaştırıyor. Dört zaman değeri aynı amaçla kullanılıyor. Sade’nin iki aşamadaki artışları böyle bir dört karelik parlaklık geçmişi oluşturmaz. Aynı değerin yeniden görülmesi ışığın kapanması veya yüzeyin açılması anlamına gelebilir. [Eş giriş tanısı](PRELIGHT.md) bunu iki ve üç kare için gösterdi.

## Burada uygulanan ayrım

[Loopshade](LOOPSHADE.md) her dönüşü aynı fazdaki başlangıçla kıyasladı. [Hatanın ayrıştırılması](PAIRERROR.md) son karede V3 ve tüm adaylar için yeniden hesaplanan iki geçişle geçmişten gelen çiftin gösterim sonuçlarını sürekli hassasiyette bile tam eş buldu. O karede kayıp yalnız temiz çifti görüntüye çevirirken kaldı. Tüm akıştaki zamansal hatada ise taşınan çiftin payı büyüktü.

[Returnlight girdileri](RETURNLIGHT-SCENE.md) tek ve çift adım sonra geri dönüşleri ayırır. Açılan duvar ile sönen aydınlatmanın 5 × 5 komşulukları iki karede yerel olarak eş tutulur. Süreyi ve fazı aynı anda değiştiren iki dönüşü doğrudan birbirinden çıkarıp saf faz etkisi diye yorumlamayacağız. Eş koşullardaki iki başlangıç fazı da ayrı incelenecek. Bu araştırma NVIDIA'nın kapalı oyun modelinin iç işleyişini doğrulamaz.
