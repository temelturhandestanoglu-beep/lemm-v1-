# 3,00 · Açılma sonrası ikinci kare

Flux ilk yaşta V3 hatasını 3,8402'den 1,8745'e indirdi. İkinci yaşta 0,5700'den 1,1863'e, üçüncü yaşta 0,0734'ten 0,4116'ya çıktı. Aynı faz farkı U iki kare önceki nesneden etkilendiği için her iki katkı yeniden duvara ait olsa bile değişim sürüyor.

[Karşı deney](age.py), bilinen 48 koşulun yalnız açık duvar merkezlerindeki hesapları yeniden kurdu. İlk iki kontrolün 1.728 sayısını tam görüntüyle 10⁻¹⁰ kod sınırında karşılaştırdı. Sonuçlarda sıfır U, sıfır M, katkı eğriliği, yön uyumu ve küçük uyuşmazlığı sonlandırma varsayımları ayrıldı. Kaydın son sütunu `reset` ile çizelgelerdeki Reclaim aynı hipotez. Bu adlar yalnız araştırma kodunda geçiyor. Ürün geçmişi ve sıfırlamaları değişmez.

Reclaim için hata tahmini A + 0,4 C − B yerine A + C − B. C, A² / max(X, 6/255) ve |A|/2 değerlerinden küçüğü. İkinci fazda farkın işareti ters çevrilir. Kalan düzeltme iki koşul birlikte sağlandığında uygulanır. U, yeni bilgi getirmeli ve iki artış eğrilikten sonra da uyuşmamalı. Düzeltmenin katsayısı önceki Flux modelinin faz katsayısıdır. Sonuçta 48 koşulda da RGB8 iz, tepe ve değişim artmadı. Buna karşılık üçüncü yaş hatası 25 koşulda, dördüncü yaş hatası 40 koşulda büyüdü. Karar ölçütleri değişmedi.

İlk hipotez Reclaim. Settle iki koşulun ortak güvenini karesine yükseltir. Hinge her kanalda ölü bölgeyi ayrı tutar. Balance, geri kalan hatanın yalnız U doğrultusuna dik bölümünü düşürür. Sabit görüntüde tamamı Bridge ile birebir eşleşmeli. Hiçbirinde gösterilmiş bir resme veya V3 çıktısına erişim yok. Bu dört seçimi yapmakta kullanılan çapraz sahne şimdi yalnız gerileme kontrolü. Başarı kanıtı için yeni görüntüler gerekli.
