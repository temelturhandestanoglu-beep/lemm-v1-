# 25. aşama · Shader içindeki imza motorun kullandığı imzayla aynı mı?

**MiniEngine örneğinde iki farklı imza gözledik.** Dört grafik işleminde motorun oluşturduğu kök imzasına geçince daha önce doğru görünen dört eşleşmenin hepsi kayboldu. Motorun örnekleyici ayarlarını ve imza sürümünü kullandığımızda dört eşleşmeyi de geri aldık.

16 Aralık 2026 · [Kod](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/ed85ecca1eb71e882ac3a805b3c82ab66588c7d9/asd) · [Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49746768668) · [Seçili günlük](kanit/49746768668-AB.txt) · [Ana rapor](RAPOR.md)

## Deney

Microsoft’un MIT lisanslı [MiniEngine/Core](https://github.com/microsoft/DirectX-Graphics-Samples/tree/f07dd946f12850a735847a3eff51e1245a2327aa/MiniEngine/Core) örneğinden 20 hesaplama, bir tepe ve dört piksel programını Windows SDK DXC ile SM 6.0 için derledik. [Kaynak listeleri](ab_source.py) ve [grafik girdileri](ab_gsource.py) boyut ve SHA-256 ile sabit. [Lisans](NOTICE) geçerli. HLSL kaynakları ve ikililer geçici çalışma dizininde kaldı. MiniEngine uygulamasını çalıştırmadık.

Kök imzası, programın kaynaklara nasıl erişeceğini tanımlar. Gömülü imzayı çıkarıp kullanmak ile motorun bağımsız oluşturduğu imzayı kullanmak iki farklı deneme. [Seçici](ab_plan.py) sırası karıştırılmış programları işledi. Dosya adı kullanmadan beş ayrı kök imzası ve dört tepe–piksel çifti buldu. Grafik hedefini RGB10A2, karıştırma ayarını alfa çıktısına bağlı varsaydık. Bu ayarlar genel olarak shader baytlarından kesin biçimde çıkmıyor.

| Önceden hazırlanan durumlar | Gömülü imza | Motorun grafik imzası | Karıştırma kapalı | sRGB |
|---|---:|---:|---:|---:|
| 20 hesaplama ve dört grafik, tek biçim | 24/24 | 0/4 | 2/4 | 0/4 |
| 20 hesaplama ve 32 grafik, dört biçim | 24/24 | 0/4 | 4/4 | 0/4 |
| Yalnız dört grafik, motor profili | 0/24 | 4/4 | 0/4 | 0/4 |

İlk sütunda 20 hesaplama ve dört grafik durumu var. Son üç sütun yalnız grafiği kapsıyor. Her değişiklik ayrı ayrı uygulandı. RDNA 4, 3 ve 2 hedeflerinde tanımlar, anahtarlar ve bunlara bağlı iki değerin özetleri aynı kapsam sonucunu verdi. İlk 24 kaydın her birinin derlenmiş anahtarı, beş ayrı WARP alt kümesi kullanılarak kontrol edildi.

[Display.cpp](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/MiniEngine/Core/Display.cpp#L285-L322) profiliyle yapılan [deneyde](ab_alt.h) serileştirme 1.1’den 1.0’a, iki statik örnekleyicinin karşılaştırma alanı 4’ten 0’a değişti. Bu değişiklikler birlikte uygulandı. Kayıptan tek başına hangisinin sorumlu olduğu ölçülmedi. Karşılaştırma programı kökü doğrudan C++ tanımından kurdu. Aday ise gömülü tanımı açıp seçilen profille yeniden yazdı. Bu işlem uygulamanın çalışan kaynak bağlantılarını değiştirmiyor.

## Sınırlar

- İlk 20 hesaplama işleminin referansı da gömülü imzayı kullandı. Buradaki 20/20 sonucu, motorun oluşturduğu hesaplama imzaları için ölçüm sağlamıyor. [27. aşama](ASAMA-27.md) bu ayrımı ele alıyor.
- Beş hatalı girdi reddedildi. Harici imza isteyen önceki örneğin 13 programı ve DXC ile imzası kaldırılmış 25 program atlandı. Karışık listede geçerli seçim değişmedi. [26. aşama](ASAMA-26.md) kullanılmayan ancak geçerli programların sayımını da düzeltti.
- İmzayı çağrıda vermeden WARP üzerinde 24/24 durum oluşturuldu. Derlenmiş eşdeğerliği [26. aşamada](ASAMA-26.md) ölçtük.
- WARP kaydı ile aday SODB’den ayrı ayrı AMD PSDB ürettik. Çalışma fiziksel AMD sürücüsünde önbellek kullanımı, kare süresi veya gerçek oyun testi içermiyor.
