# İki cevabı aynı yüzeye bağlama · 3,00

[Önceki kayıp](RIVETFENER27.md) ilk iki geçişte yoğunlaştı. [Tel tanısında](WIREPROBE26.md) ağın ilk artımı doğru olduğunda bile ikinci artım yanlış çıkabiliyor. Rengi aynı olan komşunun hazır görüntüsünü almak da hatalı olabilir. Akışla aynı yüzeye geldiği doğrulanmış ve güncel ölçümü açıklayan bir artım çifti arayacağız. Başlangıç yöntemi Tenon. İlk 44 koşul geliştirme verisi.

## İşlem

Geçmiş çifti merkezde güvenilir olduğunda Tenon'un kendi ölçümleri kalır. Düz bölgelere dokunma. Kalan merkezlerde aynı RGB16 değerine sahip, güveni en az 0,999 ve önceki yaşı en çok 2/3 olan yerleri ara. Yakın sekiz noktayı, ardından mevcut dört çapraz ve dört eksen noktasını dene. Hazır gösterim rengi, V3 verisi ve gelecekteki kareler yok.

Karşılık için komşunun ilk ve ikinci artımı A ve B. I merkezin ağ girdisi, F ölçülen artımı. İlk yuvada uyum A−F. İkinci yuvada P = post(X,X+A), v(z)=z(1−z)+1/255². B'yi I girdisine taşı, B·v(I)/v(P)−F hatasını ölç. Taşımanın eğimi güvensizse sabit artım kuralı geçerli. Her üç kanalda fark yarım kodu aşamaz. Eşitlikte ilk karşılığı koru. Birinci yuvada ilk artım her zaman F. İkinci yuvada ilk artımı A olarak kestirirken ölçülmüş F değerini I ile P arasındaki beklenen cevap farkıyla düzelt. Merkezin ölçüm hatasını koru, komşunun iki artımını olduğu gibi kopyalama.

- **Shuttle** yalnız Filament'in parlak sırtlarında uygun tek eş arar.
- **Spool** aynı sırtlarda uyum sağlayan en az iki ayrı örnek ve karşı artım aralığının her kanalda en çok bir kod olmasını ister. Aynı konuma kırpılan adresler kanıt olmasın diye resim dışı konumları dışla.
- **Loom** tek eş kuralını düz olmayan bütün girişlere genişletir. Yanlış eşin sert dokuda yeni sorun yaratıp yaratmadığını sınar.

Her model için tek kaynak, iki derleme ve aynı V3 kıyası. Önce sekiz koşulda derle ve çalıştır. Kamera, saçak, ışık verileriyle tamamla. V3, Filament, Rivet, Tenon ile aynı merkez ve yaşlarda renk adımlarını, taşma işaretlerini, en kötü kare ve yama kayıplarını ayrı say. Hiçbir modelde komşu aramasının ve ek hesabın ücretsiz olduğunu varsayma.
