# Daniel NR model kaynağı

Paketin kökündeki **KUR.bat**, oyun için Daniel model kayıtlarını hazırlar. Otomatik veri yolunda doğrulanmış bir NR kaydı varsa onu kullanır. Eksikse bu klasördeki `nvngx_dlssnr.dll` dosyasını oyuna özel model dizinine kopyalar ve `[nr]` kaydını yazar. Aynı indeksin `[fg]` kaydı da mevcut geçerli FG modelinden veya paketteki NVIDIA FG kaynağından hazırlanır.

Oyunda **Neural Rendering → Daniel** seçimini yapın. Uygun çalışma zamanı hazır olduğunda NR motoru mevcut oyun oturumunda değiştirilir; ilk hazırlık sırasında menüde geçiş durumu gösterilir. Sonraki açılışta aynı tercihi kullanmak için ayarları kaydedin. Host, ilk kullanımda seçilen ağın ağırlıklarını model DLL'sinden çıkarır.

| Dosya kimliği | Değer |
| --- | --- |
| Sürüm | 310.9.16.0 |
| Boyut | 266.424.944 bayt |
| SHA-256 | `2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f` |
| Yayın | [NVIDIA RTX Remix 1.6.1 x64](https://github.com/NVIDIAGameWorks/rtx-remix/releases/tag/remix-1.6.1) |

Köken kaydı `SOURCE.json`, özgün bildirimler `LICENSE.txt` ve
`ThirdPartyLicenses-dxvk.txt` dosyalarındadır. Kurulum ve ağ seçimi için
paketin kökündeki `DANIEL-KURULUM.md` dosyasına bakın.
