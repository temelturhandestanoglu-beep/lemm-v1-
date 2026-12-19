# Dinamik çözünürlükte Mochizuki görüntü sabitleyicisi

Sabitleyici varsayılan olarak kapalı kalır. Açıldığında etkin çizim alanı her değiştiğinde geçmiş sıfırlanır. [ResidualStabilizer.h](../../OptiScaler/dlssnr/amd/ResidualStabilizer.h) artık bu alanı sığdırabilen iki geçmiş dokusunu yeniden kullanıyor. Önceki karenin pikselleri yeni boyuta taşınmıyor. Çıkış dokusu her zaman sonucun fiziksel boyutunda kalıyor.

## Yerel karşılaştırma

[Test](../../tests/lemmylevni2/drs217.py) gerçek C++ kayıt ve boşta bırakma kodunu sayaçlı bir D3D12 taklidiyle çalıştırdı. Çıkış 1920×1080 olarak sabit kaldı. Etkin alan üç karede bir 1920×1080, 1705×960, 1919×1079, 1×1 ve 1280×720 arasında değişti. 1×1 sınır denemesidir.

| 600 sentetik kare | 2.1.16 `1a44bfe` | 2.1.17 adayı |
|---|---:|---:|
| Doku oluşturma çağrısı | 401 | 3 |
| Aynı anda tutulan en çok doku | 9 | 3 |
| En yüksek toplam FP16 RGBA piksel verisi | 123.830.416 bayt | 49.766.400 bayt |
| SRV ve UAV yazımı | 4.200 | 2.424 |

Eski başlık beklenen kaynak sınırını aştı. Aday ASan ve UBSan ile geçti. Her karede dört dış görünüm yenilendi. Sabitleyicinin üç görünümü sekiz yuvanın her birine bir kez yazıldı. Doku değişimi bu kaydı geçersiz kılıyor. Boyut, sıfırlama, okunamayan derinlik, taşan hareket alanı, üç farklı ayırma hatası ve boşta bırakma ayrıca sınandı.

İlk geçmiş çifti yalnız etkin boyutta ayrılır. Çift sığmadığında istenen boyut için yenisi hazırlanır. Ayırma yarıda kalırsa önceki kaynaklar korunur. Değişen kaynaklar sekiz yuvalık koruma süresince tutulur. Dokuzuncu boşta çağrı dokuları bırakır. Fiziksel çıkış sabitken çizim alanı uzun süre küçük kalırsa eski büyük çift tutulabilir. Tablodaki baytlar piksel sayısından hesaplandı. Donanımın gerçek VRAM tüketimi, FPS ve giriş gecikmesi ölçülmedi.

## Gölgelendirici

Geçmiş sıfırlandığında sabitleyici özgün NR sonucunu ve yeni geçmişi yazıp döner. Komşu derinliklerini ve hareketi taramaz. x64 derlemesinde [üretici](../../tools/gen_nr_guard.ps1) aynı `cs_5_0` kodunu önceden derler. Aygıta özgü işlem hattı yine ilk kullanımda oluşturulur.

[Windows WARP deneyi](../../tests/drs217_warp.cpp) 96 karede 2.1.16 ile yeni çıktıyı FP16 baytlarına kadar karşılaştırır. Her gönderimde sekiz kayıt bulunur. Alfa, etkin alan dışı, sıfırlama ve gömülü DXBC ile çalışma anında derlenen programın eşitliği denetlenir. Yerelde her iki HLSL sürümü shaderc ile SPIR-V’ye derlendi. Windows WARP sonucu bu yerel ölçümlere dahil değil.
