# Yeniden açılan bölge ile ışık değişimini ayırmak

## İki kaynağın bu deney için anlamı

Hasselgren, Munkberg, Salvi, Patney ve Lefohn, [Neural Temporal Adaptive Sampling and Denoising](https://research.nvidia.com/publication/2020-05_neural-temporal-adaptive-sampling-and-denoising), 2020. [Ön baskıda](https://research.nvidia.com/sites/default/files/pubs/2020-05_Neural-Temporal-Adaptive/NTASAD_preprint.pdf) denklem 4, uzamsal L1 hatasına çıkışın ve referansın ardışık kare farkları arasındaki L1 hatasını ekliyor. Önceki temizlenmiş görüntü hareket vektörleriyle yeniden izdüşürülüyor. Makaledeki örnek bütçesini ve ağını kullanmıyoruz. Buradaki önemli ayrım, doğru parlama ile gereksiz dalgalanmanın her ikisinin de büyük zamansal fark yaratabilmesi. Çıkışın kendi değişimini küçültmek gerçek ışık tepkisini de bastırabilir.

[NVIDIA RTX NRD, REBLUR HistoryFix](https://github.com/NVIDIA-RTX/NRD/blob/master/Shaders/REBLUR_HistoryFix.cs.hlsl#L424-L485), incelenen dosyanın Git nesnesi `fdb3c7c1674494a17d7ff154df51058fb0f3a326`. Yansıma yolunda hızlı geçmişin yerel varyansına göre parlaklık için bir aralık belirleniyor. Sınırlı ve ilk değer arasındaki seçim, hızlı ve uzun birikimlerin sürelerine ve kare sayısına bağlı. Buradaki iki geçiş hızlı ve uzun iki geçmiş anlamına gelmiyor. Elimizdeki açılma işaretini doğrudan kare sayısı olarak yorumlamak da [önceki ölçümle](PAIRAGE.md) çelişiyor.

Bu iki yayın farklı görüntü oluşturma hatlarını anlatır. DLSS'in açıklanmamış iç işleyişi hakkında bir varsayım yapılmadı.

## Deney kararı

[Bağımsız çit sahnesinde](LATTICEWALL.md) çit çekilince kalan iki çıktı arasındaki doğrudan iz ile bu izden hedef farkını çıkarınca kalan hata ters yönde değişti. Her iki değeri ve sabit duvardaki olayları koruyoruz. Geçmiş geçersizken yapılan düzeltmenin net etkisini anlamak için [yerel Vulkan tekrarında](BOUGHSURFACE.md) aynı yaşın hem olaylı hem olaysız karşılığını ölçüyoruz. Aydınlatma ve hareket ayrı tutuluyor. Burada yüksek kare farkı kendi başına hata kabul edilmiyor.

[Bir sonraki tanı](PAIRSUPPORT-PLAN.md) daha önce hesaplanmış iki bağımsız desteği tek tek sınayacak. Aynı yöndeki fark duvar işlemi öncesinde veya güvenilir çevrede zaten bulunuyorsa, eksik katkı varsayımının ne kadar doğru olduğu ölçülecek. İlave bir geçmiş tamponu, uzamsal renk ortalaması veya yeni görüntü okuması öngörülmüyor. Düzeltmeyi açmak ve geri çekmek ayrı geçişler olarak raporlanacak. Düz duvar, ışık ve doku sonuçları birleştirilmeyecek.
