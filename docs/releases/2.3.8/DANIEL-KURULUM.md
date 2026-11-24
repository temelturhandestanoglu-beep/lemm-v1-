# Daniel NR kurulumu

Arşivdeki `Ekler/NeuralHub-NR/nvngx_dlssnr.dll`, NeuralHub'a içe aktarılan
NVIDIA DLSSNR **310.9.16.0** model dosyasıdır.

## İlk kurulum

1. Oyun kapalıyken arşivin kökündeki `KUR.bat` aracını çalıştırın ve oyun
   EXE'sini seçin.
2. Kurulu NeuralHub 0.10.0-pre.1'i açın. İlk NeuralHub kurulumunda
   `Ekler/NeuralHub_v0.10.0-pre.1.zip` içindeki özgün kurucuyu kullanın.
3. NeuralHub'da **Ayarlar → İçe aktar** (**Settings → Import**) üzerinden
   `Ekler/NeuralHub-NR/nvngx_dlssnr.dll` dosyasını seçin. Daniel FG zaten
   kuruluysa iki model kaydını aynı veri klasöründe tutun.
4. Lemmylevni'nin **Neural Rendering** sayfasında **Daniel** motorunu
   seçin, ayarları kaydedin ve oyunu yeniden başlatın.

Kurulumdan sonra NeuralHub penceresinin açık kalması gerekmez. Model
dosyasını NeuralHub üzerinden içe aktarın. 2.3.7 yükseltmesinde
`KUR.bat` ile aynı EXE'yi seçin. Görünen NR kaydı tekrar içe aktarılmaz.

## Oyun içi ayarlar

**Daniel modeli** menüsünde **Otomatik**, **HT · Classic (eski ağ)** ve
**CC · Small (yeni ağ)** bulunur. Bu seçim hosta iletilen model ayarıdır.
Her iki ağ 310.9.16.0 kaynak dosyasından seçilebilir.

**Daniel geçiş sayısı** normal ağ tercihinizdir. **Daniel hızlı geçişler**
kapalı başlar. Özellik açık ve **Daniel hızlı geçiş kuvveti** 1,00'ın
üzerindeyse hosta bir ağ geçişi isteği yazılır ve uygun karede yaklaşık
görüntü etkisi için ek filtre uygulanır. Kuvvet 1,00–8,00 arasında saklanır.
1,00 nötrdür ve filtre çalışmaz. Kuvveti 1,00'a çekmek veya özelliği kapatmak
normal geçiş tercihinizi geri getirir.

Yükseltme öncesi filtre, açık sRGB aktarım bilgisi olan renk kaynağı ister.
Etiketsiz UNORM ve kayan noktalı kaynaklar atlanır. Present filtresi için
swapchain'in SDR olduğu doğrulanmalıdır. Filtre atlanırsa varsa doğrulanmış
Daniel çıktısı kullanılır. Özellik açık ve kuvvet 1,00'ın üzerindeyken tek
ağ geçişi isteği sürer.

Kalite, geçiş, yapı ve ton için 2.3.7'de kullanılan canlı ayar yolu korunur.
Sürgüyü bırakmak veya düzenlerken menüyü kapatmak son seçimi iletir. Hata
görünürse **Daniel ayarlarını yeniden ilet** düğmesini kullanın. Host yeni
dosyayı kendi denetim döngüsünde okur. Menü, ayarlar oturum dosyasına
yazılıp geri okunduğunda bunu bildirir. **Ayarları Kaydet** tercihleri
sonraki açılışa saklar.

## Özel veri yolları

`[DanielMFG]` altındaki `DataPath`, NeuralHub'ın `index.ini` dosyasını ve
ilgili `[nr]` / `[fg]` model kayıtlarını içeren veri dizinini göstermelidir.
`RuntimePath` 0.10 host dizinini gösterir. 32 bit oyunda x64 yardımcı süreç
bu yollara erişebilmelidir.

Otomatik arama önce çalışan x64 çekirdeğin komşu `DanielMFG/runtime` ve
`DanielMFG/data` yollarına, ardından eski oyun içi konuma ve kayıtlı
NeuralHub kurulumuna bakar. Yalnız FG bulunan bir dizin önce seçilirse
`DataPath` değerini iki kaydı da içeren veri dizinine yöneltin. Yükseltme
kullanıcıya ait yolları ve model dosyalarını korur.

## Dosya kimliği

- Model SHA-256 `2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f`.
- Modelin özgün dağıtımı [NVIDIA RTX Remix 1.6.1 x64](https://github.com/NVIDIAGameWorks/rtx-remix/releases/tag/remix-1.6.1).
- NeuralHub 0.10.0-pre.1 hostu ABI 1, 15.724.544 bayt, SHA-256
  `2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89`.
