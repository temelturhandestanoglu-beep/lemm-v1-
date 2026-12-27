# Duvar geçişi · Yalnız 3,00 için neden sınaması

Koyu düz zemindeki kayıp [23. seride](ORCHARDSURFACE.md) Plum’ın iki renk eğrisi, parlaklık ve duvar taşıması birlikte değiştiğinde görüldü. Yeni deneyde ton, oyun ayarı ve diğer bütün yollar sabit kalacak. Soru, duvar düzeltmesi öncesi çifte yaklaşmanın etkisini tek başına ayırt etmek.

1. **Plum** eski çalışmanın birebir tekrarı. En çok yarım ağırlık ve g_new kod sınırı var.
2. **Plain** yalnız son iki taşıma işlemi kapalı. Önceki duvar düzeltmesi ve 3,00 renk denklemi çalışır.
3. **Full** aynı koşulda taşıma tam. İlk iki yürütme sonucunu doğrudan kullanır.
4. **Phase** ilk geçişi a = P − X, ikincisini b = Q − P alır. Duvar düzeltmesi öncesi çiftten yalnız o karede yenilenen katkıyı geri taşır. Yuva 0 için dP = P₀ − P, dQ = dP. Yuva 1 için dP = 0, dQ = Q₀ − Q − (P₀ − P). Her iki çıkış geçerli aralığa kırpılır. Faz düzeltmesinde işlem sonrasındaki katkı, ham ağ çıktısının yaklaşık karşılığıdır.

Önceki denetimlerin aynı girdileri kullanılacak. V3 ve Aspen saklanan ölçümleri bağımsız kontrol olarak alınacak. İki vekil ağ, üç açılma koşulu ve karanlıktan aydınlığa geçiş, koşul başına eşli 12 kare. Eski Plum ve yeni Plum sonuçlarının tüm seçilmiş RGB8 baytları eşleşmeli. Duvar maskesi dışındaki farklar ve olaysız eşin farkları ayrıca kontrol edilecek. İlk altı yaştaki iz ve dalgalanma, renk ve yerel en kötü artışlar, duvar koşulunun açılış ve kapanışının etkisi ayrı ölçülecek. Başarı eşiği değişmez. Bu tanı bilinen sahnelerle sınırlı ve CI karelerine eklenmez.
