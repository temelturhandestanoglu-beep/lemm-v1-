# 27. aşama · MiniEngine’in kullandığı kök imzalarıyla karşılaştırma

**Gömülü imzaya göre hazırlanan 24 kaydın yalnızca beş anahtarı motor profiliyle ortak çıktı.** Aynı SM 6.0 programlarına motorun kaynak kodundan doğruladığımız kuralları uyguladığımızda 24 tanım, 24 anahtar bağlantısı ve 48 derlenmiş değer eşleşti. Bu sonuç RDNA 4, 3 ve 2 hedeflerinde aynıydı.

16 Aralık 2026 · [Kod](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/868c94ade42125f73bbea9d427cff83d6bc34dd0/asd) · [Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49748982338) · [Seçili günlük](kanit/49748982338-AD.txt) · [Ana rapor](RAPOR.md)

## Önceki sonuç neden değişti?

[25. aşamanın](ASAMA-25.md) ilk denemesi, aynı imzayı hem adayda hem WARP referansında kullanmıştı. O test serileştirme ve derleme yolunu denetledi. Bu kez [WARP tarafında](ad_ref.h) hesaplama ve grafik imzalarını motorun kaynak koduna göre ayrı ayrı kurduk. [Aday](ad_compute.h) gömülü imzayı D3D12 ile açıyor, yalnızca dört tanıdık hesaplama düzenini kabul ediyor, sürüm ve örnekleyici alanlarını değiştiriyor. Grafik için [Display profili](ab_alt.h) kullanılıyor. Her iki yolun kuralları da aynı Microsoft kaynak sürümünden geliyor. MiniEngine uygulamasının kendisi çalıştırılmadı.

| İmza ailesi | Durum | Kaynaktan alınan ayrıntı |
|---|---:|---|
| [SSAO](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/MiniEngine/Core/SSAO.cpp#L89-L107) | 4 | [Gömülü tarifte](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/MiniEngine/Core/Shaders/SSAORS.hlsli) bulunmayan beşinci parametre, t5 konumunda SRV |
| [Bitonic sıralama](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/MiniEngine/Core/BitonicSort.cpp#L53-L71) | 5 | İki sabit bloğu ve iki tablo, statik örnekleyici yok |
| [PostEffects](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/MiniEngine/Core/PostEffects.cpp#L126-L162) | 6 | Dörder girdili UAV ve SRV tabloları, iki örnekleyici |
| [GraphicsCommon](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/MiniEngine/Core/GraphicsCommon.cpp#L265-L284) | 5 | Onar girdili tablolar ve üç örnekleyici |
| [Display](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/MiniEngine/Core/Display.cpp#L285-L322) | 4 | RGB10A2 hedef, iki işlemde önceden çarpılmış alfa, ikisinde karıştırma kapalı |

[RootSignature.cpp](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/MiniEngine/Core/RootSignature.cpp#L154-L159) imzaları 1.0 biçiminde serileştiriyor. Statik örnekleyicilerde karşılaştırma alanı 0. SSAO’ya t5 eklenmesi profile özgü bir kural. Başka bir uygulamaya uygulanamaz.

## Aynı profil, farklı program dosyaları

[Core.vcxproj](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/MiniEngine/Core/Core.vcxproj#L49-L56) masaüstünde [Desktop.props](https://github.com/microsoft/DirectX-Graphics-Samples/blob/f07dd946f12850a735847a3eff51e1245a2327aa/MiniEngine/PropertySheets/Desktop.props#L16-L19) ayarlarını da alıyor. İkinci derlemede SM 6.2 ve `_GAMING_DESKTOP=1` birlikte seçildi. Üçüncü kümede bu derlemenin gömülü imzaları DXC ile çıkarıldı. DXIL, PSV0, ISG1 ve OSG1 bölümlerinin değişmediği 25 dosyanın her birinde kontrol edildi.

| Birbirine karşı sınanan iki küme | Aynı ham tanım | Ortak anahtar | Aynı anahtara bağlı ortak değer |
|---|---:|---:|---:|
| Gömülü imza ve motor imzası, SM 6.0 | 0/24 | 5/24 | 10/48 |
| Motor imzası, SM 6.0 ve masaüstü 6.2 | 0/24 | 0/24 | 0/48 |
| Masaüstü 6.2, imza bölümü varken ve çıkarıldığında | 0/24 | 0/24 | 0/48 |

**Aynı HLSL kaynağı farklı önbellek anahtarları verdi.** Hatta iki SM 6.2 girdisi de aynı motor imzasını çağrıda kullandı ve program bölümleri aynı kaldı. Buna rağmen birinin PSDB anahtarları diğerini karşılamadı. Derleyicinin anahtarı tam olarak hangi alandan türettiğini bu deney ayırmıyor.

Her kümenin kendi dosyaları ve doğru motor profiliyle hazırlanan adayları ise kendi WARP referanslarıyla 24/24 eşleşti. Her küme ve her hedef için 48/48 değer doğrulandı. Her değer karşılaştırması anahtar, tür ve içerik özetini kapsıyor. WARP’ın iki ortak cihaz kaydı hesap dışında. Sıradan bağımsız anahtar kontrolü için her tam kaydın beş ayrı alt kümesini de derledik.

## İmzası çıkarılmış dosyalar ve tekrar üretim

Bu aşamada 25 programın imzasız kopyasının SHA-256 kataloğu ve tam verisi aynı Windows çalışmasında mevcuttu. [İkinci kopyayı](phase27.py) ters sırada ürettik. Katalogla eşleşen baytları kullandık. Katalog olmadan 25 imzasız programın tamamı atlandı. Üç yanlış küme ve yanlış shader modeli reddedildi. [28. aşama](ASAMA-28.md) bu bağımlılığı ayrı bir Windows çalışmasında sınar.

[Mevcut örnek işinde](../.github/workflows/asd.yml) `phase25.py` AB ve AC sonrasında AD’yi çalıştırır. Derleyici sürümleri, uygulama kimliği, kaynak ve lisans koşulları [25](ASAMA-25.md) ve [26](ASAMA-26.md) ile aynı. [Yerel test](ad_test.py) 100 farklı sırayı kabul etti, 150 eksik, bozuk veya çelişkili birleşimi reddetti. WARP üzerinde uygulama açılmadı, çizim veya kare süresi ölçülmedi. Fiziksel AMD sürücüsünün önbellek kullanımı ve oyun içi etkisi bilinmiyor.
