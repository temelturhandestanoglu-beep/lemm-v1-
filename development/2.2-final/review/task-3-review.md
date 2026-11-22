# Görev 3 bağımsız incelemesi

**Verdict: Approved**

İncelenen fark `f1a56aa1d6f74a051b73f46b93a36e65e40aea54..761a86cf452a87fd35f7676686ede5311bfa1ebe`. Kapsam uygunluğu ve kod kalitesi onaylandı.

| Önem | Bulgular |
|---|---|
| Critical | Bulgu yok. |
| Important | Bulgu yok. |
| Minor | Bulgu yok. |

## Üretim davranışı ve kapsam

- `OptiScaler/legacy_motion/motion/NrExposureTrust.hlsl:95` önceki luma örneğini, güncel luma ve hareketin okunduğu aynı tamsayı pikselin merkezinden başlatıyor. Hareketin yönü ve ölçeği korunuyor. Bu ifade, aynı shader'ın piksel başına geçmiş örneklemesiyle uyumlu (satır 118–119). Kaynak değişikliği bu ifadeyle sınırlı.
- `OptiScaler/Config.h:330` pozlama seçeneğini varsayılan kapalı tutuyor. `OptiScaler/legacy_motion/motion/TrustMask_Dx12.cpp:423` ve satır 459 yerel NR, seçenek ve PSO varlığına göre gerçek shader'ı seçiyor. Aşağıdaki kapalı/açık Vulkan ölçümleri aynı pozlama shader'ının iki sabit ayarını kapsıyor. `OptiScaler/dlssnr/amd/ResidualStabilizer.h:27` maskeyi kullanan geçerli yolda 0,5 altını kabul ediyor. Dolayısıyla 73 geçmişe izin veriyor, 218 reddediyor.
- `tests/f5_vulkan_dispatch.h:30` isteğe bağlı sayaç verilirse binding 9'u depolama tamponu yapıyor. Satır 41 ve 57 aynı kararı havuz ve tanımlayıcı yazımına uyguluyor. `tests/scene_continuity25_vulkan.cpp:12` gerçek R8_UNORM çıktı görüntüsü ayırıyor, satır 14 ve 24 dört baytlık sayacı bağlıyor. Sayaçsız Match/Smooth için eski görüntü tanımlayıcısı korunuyor. İlgili llvmpipe kayıtlarında Match 64 sahne/9.152 piksel ve Smooth 10 vaka geçti.

## Testlerin ve kanıtın bağımsız kontrolü

- `tests/test_scene_continuity25.py:25` belirtilen kaynaktan gerçek PrepareTrust gövdesini alıyor. `tests/scene_continuity25.cpp.in:2` gerçek kazanç yardımcısını içeriyor. Satır 13–21 texel merkezinde örnekleyen bilineer clamp işlemini, satır 59–61 grup şeritleri ve kazanç ölçümünü gerçekleştiriyor. Yirmi CPU koşulunda sabit zeminin piksel kaydı ile iki eksenli hareketin işaret ve ölçeği ayrıştırılmış.
- `tests/scene_continuity25_inputs.py:84` doğru örneği iki sütun sola, bir satır aşağı taşıyor, 1,20 veya 0,85 ile çarpıyor. Tam görüntü vektörü (-4,+2) ve ölçek 2. Ters/iki kat vektör yalnız dokuz ölçüm noktasına veriliyor. `tests/test_scene_continuity25_vulkan.py:84` örnek noktalarda sabit sayısal beklentileri denetliyor. Satır 104 önceki gerçek R8 düzleminin tamamını geri besliyor. Satır 107–118 ilk kare, kesme, beyaz flaş, derinlik açılması, tel ve sabit luma nişangâhını kapsıyor. Ayrı mevcut rota/HUD/kesme testlerinin kayıtları hem önce hem sonra mevcut. İki yeni testin girdileri ve C++ yürütücüleri depoda. Harici araç/sürücü açık komut satırı girdileri.
- C4 referansını doğrudan `git show ed158614d479f67b24c8f9bcde73ad9cef3f46fd:<path>` ile doğruladım. C4 shader SHA-256 `3c3dac4f4a037597fb6f0d3a66e06d012fc3c3882ba875abfad09d67687eb736`, aday `3f25e414b5f653dce2640331338e949953c3c82cf4fd9eaaebd8f1685f00c728`, iki sürümde ortak include `6def44b5175c8024886ef013d8745b46f9d3fb0fc29d1ca5728ea834addef7c2`. Vulkan kayıtlarındaki test, bağlayıcı ve shader kimlikleri dosyalarla eşleşti.
- `OptiScaler/legacy_motion/motion/NrExposureTrustShader.h:5` içinden çıkardığım 10.328 bayt, iki bağımsız derleme kaydındaki `scene-run/{dxil,dxil-check}/Trust.cso` dosyalarıyla bayt bayt aynı. DXIL SHA-256 `4e228c6faa31be09935faa00c9f6a4da1a3dcc6681012295c9ecd5fbf9f3f201`. C4 ve aday SPIR-V özetleri sırasıyla `91b394f662606359cbd5ec8a0a29bc853e237a97ba5d6620c1594ce0597dd400` ve `5625e5aa637537aad6bb9e9c8663d6b3eef64c04fc9d90b370786fd61dc21301`. SwiftShader sürücü dosyası `0370ba973a74faa50a2d191fcc14e697b51e8485ec778bafb6539064e66b9a3a`.
- `scene-run/SHA256SUMS` içindeki 554 dosyanın tamamını doğruladım ve `scene-run/compare.py:19` karşılaştırmasını yeniden çalıştırdım. Elli C4/aday girdi çifti ile 25 kapalı çıktı düzlemi bayt eşit. Yalnız iki boyuttaki sahte kazanç ve iki gerçek hareketli kazanç vakasının açık düzlemleri değişiyor. C4'te beklenen dört CPU ve dört Vulkan ihlali var. Adayda 20 CPU ve 50 Vulkan vakası geçti. 24×24 ve 31×19 duman hedeflerinde koruma açıkken 73→218 geçişi ölçülmüş. Her iki aday sahnede açık/kapalı maskeler tüm düzlemde eşit.
- `scene-run/mutate.py:28` çıkış kodu 1 ve mutasyona özgü vaka istiyor. Beş sonuç kaydını ilgili 50'şer shader vaka kaydıyla karşılaştırdım. İşaret/ölçek/kazanç/kesme/geçmiş mutasyonları sırasıyla 4/2/4/2/6 ihlal üretiyor. Üretim ve test paketlerini bu incelemede değiştirmedim, tam paketi tekrar çalıştırmadım.
- SwiftShader üzerinde yürütülen kod SPIR-V. DXIL için derleme ve bayt eşliği doğrulandı. Rapordaki sonuçlar sentetik maske çıktısı ve ilgili CPU politikalarıyla sınırlı. Fiziksel GPU, oyun, sağlayıcı veya görüntü kalitesi iddiası yok.
