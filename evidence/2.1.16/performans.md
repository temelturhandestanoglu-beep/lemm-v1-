# 2.1.16 performans değişiklikleri

Aşağıdaki 8 bit eşleme ölçümleri önceki yerel yönteme aittir. [Yeni 8 ve 10 bit SDR yöntemi ve maliyeti](renk-ayrinti.md) tüm karedeki RGB farklarını korur.

19 Aralık 2026 · Karşılaştırma temeli [0ec00597](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/0ec005974e906bce3d1b3566ca3c0e9a44d7ff1f)

Amaç aynı kareyi daha az iş yaparak üretmek. Model, renk güçleri, çözünürlük, Frame Reuse, VSync, kare sınırı, gecikme, kuyruk ve kare çarpanı ayarları değişmedi. Önceki oturumlardaki [oyun başına sınırlar](../../arastirma/performans/dx9-compute-216.md) hâlâ geçerli. Fiziksel kartta bu değişikliklerden kaynaklanan FPS artışı veya gecikme farkı ölçülmedi.

## Aynı veriyi tekrar okuyan işlemler

| Yol | Değişiklik | Doğrulama |
|---|---|---|
| [8 bit ton eşleme](../../OptiScaler/dlssnr/amd/GoruntuKoruma.h) | 8×8 grubun tamamı dört komşu karonun 16 düzeyine bakıyor. Her iş parçacığı bir düzeyin dört değerini ortak belleğe alıyor. 1 KiB ortak bellek ve bir grup eşzamanlaması karşılığında tam grupta 2.048 ayrı R32 okuması 256'ya iniyor. | [WARP karşılaştırması](../../arastirma/renk/seviye-esleme/warp216.py) aynı girişleri eski ve yeni programa veriyor. Her etkin pikselin FP16 RGBA bitleri eşleşmeli. Ayrıca CPU başvurusuyla karşılaştırılır. |
| HUD veya zamansal koruma | Eski ayrı ton ve renk ayarları kapalıyken 16×16 blokta değişen pikseller tek bir kayan nokta dizisinde sayılıyor. Geçerli alan doğrudan boyutlardan hesaplanıyor. Kaynakta iki float4 dizisi toplam 8 KiB tutuyordu. Şimdi tek dizi 1 KiB. | [Ara tampon karşılaştırması](../../tests/lemmylevni2/guard214.py) değişim oranını, piksel sayısını, maskeyi, geçmişi ve resmi ayrı sınar. Derleme veya program oluşturma hatasında önceki yedek yol korunur. |
| [Doğrudan BGRA8](../../OptiScaler/dlssnr/amd/PresentExperimental.h) | NR yanıtı ile arka tampon aynı BGRA8 UNORM biçimindeyse uygun karelerde bir tam ekran çizimi ve ona ait kaynakların kurulması kalkıyor. Yalnız etkin alan kopyalanıyor. | [Kopya testi](../../tests/lemmylevni2/compose214.py) bütün kanal kodlarını, alfa değerini, daha geniş kaynağı, diğer biçimleri ve durum geçişlerini doğrular. |
| [RenoDX](../../third_party/mochizuki/windows/src/core/nr_renodx.cpp) | Mevcut Vulkan bağlama kümesini ararken normal boyutlu metin anahtarı geçici yığın belleğinde hazırlanıyor. Yalnız saklanacak anahtarın sahipliği haritaya geçiyor. | [CPU testi](../../tests/lemmylevni2/renodx216.py) eski anahtarla birebir karşılaştırır. Sahipliği dışarıda olan görüntüler, önbellek temizleme ve büyük anahtarlar dahildir. |

3840×2160 görüntü 129.600 tam iş grubu içerir. Eşleme açıksa son aşamada renk hücrelerinin mantıksal okuma sayısı 265.420.800'den 33.177.600'e iner. Bu %87,5 azalma yalnız bu tablonun okunmasına aittir. GPU önbellekleri, ortak bellek trafiği ve grup beklemesi gerçek süreyi etkiler. Kenardaki eksik gruplarda da 64 iş parçacığı bariyere katılır. Eşleme kapalıyken ön yükleme ve bariyer çalışmaz.

BGRA8 kopyasında toplam görüntü trafiği devam eder. Sabitleyici, koruma veya foveation sonucu işlenmişse ya da kaynak biçimi uyuşmuyorsa önceki çizim yolu devam eder. [Cronos tamponları](cronos.md) ayrıca ve yalnız bütçe yeterliyse yeniden kullanılır.

RenoDX'in anahtar araması Linux x86-64 üzerinde GCC 14.2 ile test edildi. Altı görüntü ve bir tamponun önceden kurulmuş bağlama haritalarında her koşuda 200.000 isabet ölçüldü. Üç koşunun ortanca sonucu isabet başına 520,1 ns'den 143,6 ns'ye indi. Anahtar aramasının yaptığı geçici tahsisler her koşuda 1.800.000'den sıfıra indi. Haritaları kurmak, yeni kaynak oluşturmak ve Vulkan işi bu deneye dahil değil.

## Önceki yerel adayın görüntü deneyi

[CPU deneyi](../../arastirma/renk/seviye-esleme/stress216.py) eşleme algoritmasının davranışını gösterir. Aşağıdaki tabloda yapay NR uygulanan tek karede girişe göre mutlak RGB hatasının kanal ortalaması 0–255 ölçeğindedir. Bir pikselin üç kanalındaki en büyük mutlak hata ham NR'ye göre artarsa o piksel kötüleşmiş sayılır.

| Boyut | Ham NR | %50 eşleme | %100 eşleme | Kötüleşen piksel oranı, %50 / %100 |
|---|---:|---:|---:|---:|
| 2560×1440 | 3,319 | 1,790 | 0,407 | %0,203 / %0,514 |
| 3840×2160 | 3,307 | 1,763 | 0,341 | %0,177 / %0,465 |

4K örneğinde en büyük yerel kötüleşme %50 güçte 3, %100 güçte 7 koddu. Bu karşılaştırma eşlemeyi açmanın etkisini gösterir. Performans değişiklikleri ayrıca eşleme gücü sabit tutularak sınanır. Giriş ve NR yanıtı aynı olduğunda 12 boyutta 15.219.142 pikselin tamamı 8 bite geri çevrilince aynı kaldı. Doku ve ayrıntının görsel değerini bu hata ölçüsü tek başına açıklamaz.

## Tekrar çalıştırma

Kök dizinde CPU testleri için NumPy ve C++17 destekli GCC gerekir.

```sh
python3 -I -B arastirma/renk/seviye-esleme/stress216.py
python3 -B tests/lemmylevni2/renodx216.py
python3 -B tests/lemmylevni2/renodx216.py --bench
```

Windows WARP için MSVC komut ortamı, NumPy ve Git geçmişinde yukarıdaki temel gerekir. 2.1.16 iş akışı ilgili commit'i kendisi getirir. Süre kayıtları yazılımsal işlemci yürütmesi, kopyalar ve bitiş beklemesini kapsar.

```powershell
python -X utf8 -I -B arastirma/renk/seviye-esleme/warp216.py
```

[DX9 deneyi](dx9.md) mevcut CPU kopyası ile SSE2 akış yazmasını dönüşümlü çalıştırır. Başarı için bütün satırlar eşleşmelidir. İkinci yöntemin süreleri kaydedilir. Oyunda etkinleştirilmez.
