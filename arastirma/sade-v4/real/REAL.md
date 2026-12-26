# Eğitimli ağla Linux Vulkan deneyi

Amaç, Sade V3'ün gerçek Small veya Silver çıktısını aldığı yolu uçtan uca sınamak. Sahne yapay, ağ çağrıları `nr::Runtime::record_engine` üzerinden yapılıyor. Bu deney, RDNA2 uyumlu SPIR-V yolunu kullanır. RDNA4 OPTIMIZED, bir oyunun Windows sunum zinciri ve NVIDIA referansı kapsam dışındadır.

## Yerel doğrulama

`08e6440e` tabanında C++20 derlemesi ve bağlantı tamamlandı. Vulkan başlıkları 1.4.370 kullanıldı. Yerel ortamda `glslangValidator` olmadığı için üç hesaplama gölgelendiricisinin C++ başlıkları kurulu `libshaderc.so.1` ile üretildi. Aşağıdaki betik CI için projenin kullandığı glslang yolunu izliyor. Test-2 arşivinde Small ve Silver için ayrı ayrı 134 dosya hazırlandı. Her iki modelin SHA-256 özeti doğrulandı. Yerel Vulkan yükleyicisi `vkCreateInstance` çağrısında -9 döndürdü. Sınama kodu 77 ile çıktı. Bu ortamda alt grup hesabı ve ağ çıkarımı çalıştırılamadı.

## Komutlar

Depo kökünden çalıştırın. Linux, Bash, Python 3, C++20, glslangValidator, güncel Vulkan başlıkları ve libvulkan.so.1 gerekir. Sistem başlıkları eskiyse `LEMMYLEVNI_VULKAN_HEADERS` değişkeni `vulkan/vulkan.h` dosyasını barındıran include dizinini göstermelidir. `ZIP` yerel tam kurulum arşivinin yoludur.

```bash
runner=arastirma/sade-v4/real/trained.sh
ZIP=/veri/Lemmylevni-2.1.20-Test-2-Tam-Kurulum.zip
SADE_PREPARE_ONLY=1 bash "$runner" "$ZIP" small
SADE_PREPARE_ONLY=1 bash "$runner" "$ZIP" silver
bash "$runner" --probe
for model in small silver; do
    for strength in 1 2 3; do
        SADE_STRENGTH=$strength SADE_RGBA="$PWD/$model-$strength.rgba" \
            bash "$runner" "$ZIP" "$model" 56 || exit $?
    done
done
```

Dördüncü bağımsız değişkenle farklı bir RenoDX SPIR-V dizini verilebilir. Bu dizin tüm gerekli gölgelendiricileri içermelidir. Ağın gölgelendiricileri ve doğrulanan ağırlıkları arşivden gelir. Dosyalar geçici klasöre kopyalanır ve çıkışta kaldırılır. `SADE_RGBA` verilirse seçilen dosyanın üzerine ardışık 320 × 320 RGBA8 kareler yazılır. Arşiv, model ve çıktı dosyalarını Git'e eklemeyin.

## Sonucu okuma

- `ASSETS_ONLY` yalnızca arşiv hazırlığını gösterir. `--probe` ağı başlatmaz.
- Sürücüden 32 şeritli hesaplama alt grubu, açık çalışma grubu bellek düzeni, 8 ve 16 bit erişim, FP16 ve tampon adresi desteği istenir. Ardından ayrı bir hesaplama gölgelendiricisi, 32 iş parçacığının tek alt grup oluşturduğunu ve her birinin karşı şeritten doğru değeri okuduğunu sınar. `shuffle-mask=ffffffff` beklenir.
- 77, Vulkan aygıtı açılamadığında veya alt grup doğrulaması başarısız olduğunda döner. CI bunu başarılı ağ testi saymamalıdır. Diğer sıfır dışı sonuçlar hata olarak incelenmelidir.
- `TRAINED_SMOKE_PASS` için doğru standart ağ, etkin Sade V3, sıfırdan büyük ağ komut sayısı, başlangıçta iki ve sonraki karelerde bir çağrı, kullanılan geçmiş, sabit alfa ve girdiden farklı, tek renk olmayan çıktı gerekir.
- Sahne karanlık bir desen üzerinde kare başına sekiz piksel ilerleyen parlak bir şerittir. Her 28 karede geçmiş sıfırlanır. Derinlik kullanılmaz. 56 karelik örnek iki döngüdür. Kuyruk her karede okunmak üzere bekletilir. Bu yüzden testin süresinden FPS veya giriş gecikmesi çıkarılamaz. Ghosting ve görüntü eşdeğerliği ayrıca ölçülmelidir.

## Dal üzerindeki yetenek ölçümü

[51977497627](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51977497627) koşusunda varsayılan sürücü 8 şerit bildirdi. 1024 bit vektör genişliği isteğinde 32 şerit bildirse de 32 iş parçacığından iki alt grup üretti. Doğrulama maskesi `00000000` çıktı. 77 sonucu nedeniyle eğitimli model adımı atlandı. İşin başarıyla sonlanması yalnızca yetenek sınamasının rapor ürettiğini gösterir. Çalıştırıcı üzerinde Small veya Silver görüntüsü oluşmadı.
