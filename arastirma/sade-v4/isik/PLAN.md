# 3.00 · Koyu duvar ve ani ışık

Çalışma tabanı d6266332. V3 ve önceki hibrit sabit. Önce first.py --require-clean ile önceki koyu duvar ve ışık hatasını göster. Sadece geçici shader üret, yalnız görünen 2 üzeri ek katkıya müdahale et. Ağ, kalıcı veri ve kuyruk aynı kalacak.

Aynı iki vekil ağda V3 ve hibriti yeniden üret. 1 ve 2 için tam eşitlik, her yolda ağ girişleri, çağrı sayısı ve sıfırlama koşulları aynı olmalı. Her koşulda V3'e göre yeni açılan duvarın ilk üç karesinde, hiç kapanmayan alanda, ışık dönüşünün ilk iki ve altı karesinde, iz alanı ve şiddetinde, renkte ve zamansal değişimde gerileme ara. Kesirli kaydırma, duruş, kasıtlı B hatası ve dış taşmasını ayrıca değerlendir. Bir kazanım diğer zararı örtmesin. Başka tonlarda açılma ve ani ışık için yeni sabit geçmişli eşlenmiş örnekler ekle. Ayrı tutulan eski 32 karoda üç stil için hibritin N3 RMS kazancını ve N1 değişimini açıkça göster. Üstünlük için hiçbir hedefi gevşetme. Tek sahne ve vekil sonuçları ürün kabulü sayma. Gerçek GPU süresi, FPS ve gecikme ölçümü yoksa ürüne alma.

İlk karşılaştırma sırayla kaynak parlaklığı, onarılmış merkez ve onarılmış merkez ile sınırlı komşu etkisi. Kaynak hareketine bağlı açma kapama yok. Düzeltme tavanı kanal başına 2/255. Sonraki araştırmaları ayrı olarak kaydet.
