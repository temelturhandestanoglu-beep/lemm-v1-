# Sıçrama hangi aşamada görülüyor?

[Eğik hareketin](DIAGONAL.md) sekiz koşulunda aynı pikselleri iki farklı noktada ölçtük. Birincisi Settle içinde son 3,00 artışına giren sınırlanmış Q değeri. İkincisi adayın son çıktısı. Geçici ölçüm gölgelendiricisi yalnız Q'yu kayda yönlendiriyor. Bu görüntü bir V4 adayı olarak puanlanamaz ve üründe kullanılmaz. V3'ün renk farkları değişmeyen merkezleri yalnız C++ ölçüm kodu seçer. İşaretçi ve aday hesapları arasında veri aktarımı yok.

Önceki ve şimdiki karede aynı arka planı gösteren, V3'te R−G ve B−G değişmeyen 5.983.618 piksel geçişi var. Her noktada iki renk farkındaki adımın mutlak maksimumu bir kodu aşarsa büyük sayılır. Girişte 1.623 geçiş bu koşulu sağladı. İlk geçiş 0. kareden 1. kareye, duruş ise 6→7 ve 7→8 geçişleridir. Bu kolonlar çıkış toplamına dahildir.

| Yöntem | Girişte büyük, çıkışta küçük | Yalnız çıkışta büyük | İkisinde de büyük | Çıkış toplamı | İlk geçişte | Duruşta |
|---|---:|---:|---:|---:|---:|---:|
| Shield | 1.415 | 8.624 | 208 | 8.832 | 7.802 | 208 |
| Track | 1.283 | 9.197 | 340 | 9.537 | 7.825 | 324 |
| Settle | 1.201 | 17.471 | 422 | 17.893 | 14.278 | 1.132 |
| Joint | 912 | 85.772 | 711 | 86.483 | 14.404 | 24.572 |
| Radial | 1.010 | 45.389 | 613 | 46.002 | 14.282 | 10.691 |
| Collar | 916 | 83.847 | 707 | 84.554 | 14.386 | 23.961 |
| Rebuild | 942 | 75.422 | 681 | 76.103 | 14.437 | 20.461 |

Radial'ın yeni adımlarının 45.389'u (%98,67) yalnız son çıktı tarafında sınırı geçti. Settle için aynı sayı 17.471. Ayrıca Settle’ın çıkışta büyük adımlarının 14.278’i ilk geçişte. Dolayısıyla bu hareket örneğinde başlatma ve duruş ayrı incelenmeli. Ölçüm, son işlemdeki hangi işlemin sorumlu olduğunu ayırmaz. Örneğin girişin bir kodluk değişimi, tam sayı yuvarlamasıyla veya faz dağılımı değiştiği için iki koda çıkmış olabilir. İşaretçi RGB8’dir, ham Q’nun iki karede birebir aynı olduğunu göstermez.

[Kaydın](evidence/attribution.json) her birinde giriş maskesi, çıkıştaki büyük değişim sayısı ve toplam çıkış büyüklüğü eğik hareketin ayrı ölçümüyle birebir eşleşti. Yedi adayın ve V3'ün çalıştırılan SPIR-V özetleri de aynıydı. İki ağla 864 ek tanı karesi ana ve bağımsız sınav toplamlarına katılmadı. Tekrar için depo kökünde Vulkan ortamında `python3 -B arastirma/sade-v4/odak/attribution.py "$V3DIR"` ve `python3 -B arastirma/sade-v4/odak/transitions.py` kullanın.
