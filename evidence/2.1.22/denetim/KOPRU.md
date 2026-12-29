# x86 köprüsü için kaynak ömrü ve sürüm karşılaştırması

## DX9-TABLE-01 · Şüpheli RAM tutma · N dışında

**Gözlenen davranış**

x86 oyun sürecinde [Bridge::SetInterval](../../../tools/dx9-x86/bridge.h#L997-L1009) yeni aygıt, takas zinciri ya da pencere kimliği için bir çift ekliyor. Önceden görülen adreslerde değeri değiştiriyor. [Tablodaki](../../../tools/dx9-x86/bridge.h#L830) eski kayıtları silen bir kod yolu bulunmadı. Tablo nesneyi sahiplenen bir COM başvurusu tutmuyor. Kimlik ve sunum aralığı değerlerini saklıyor. Bu davranış her iki sürümde de aynı.

[DX9](../../../tools/dx9-x86/proxy.cpp#L569-L619) ve [DXGI](../../../tools/dx9-x86/proxy_dxgi.cpp#L358-L384) çağrı yolları ile [OpenGL köprüsü](../../../tools/dx9-x86/proxy_gl.cpp#L492-L518) tabloyu kullanıyor. [Köprünün ömrü süreçle aynı](../../../tools/dx9-x86/proxy.cpp#L368-L369). Oturum sürerken yalnız eskiden kullanılmış bir kimliğe ait kayıt da kalabiliyor. Adreslerin ne kadarının bir oyunda tekrar kullanılacağı ölçülmedi.

**Tekrar ve sınırlar**

[Deney düzeneği](../../../tests/lemmylevni2/dx9_intervals222.py) iki kaynaktaki özgün tablo bildirimini, SetInterval ve Interval gövdelerini kullanıyor. Linux x86-64, g++ 14.2.0, C++20, -O2. Sürüm başına üç ayrı süreçte dört adres havuzu sınandı. Her döngüde bir aygıt kimliği oluşturulup değer yazılıyor, okunuyor ve yapay aygıt yok ediliyor. Her havuz için 4.096 döngü, 13 kayıt noktası, toplam 312 örnek. Veri yapısının büyüklüğü gözleniyor. Tanıtıcılar, oyun RAM'i, gerçek Direct3D aygıtları, x64 yardımcı ve ekran kartı belleği ölçülmüyor.

| Farklı adres | İlk örnek | Son örnek | Tepe kapasitesi | Son mantıksal boyut, test süreci |
|---:|---:|---:|---:|---:|
| 1 | 1 | 1 | 1 | 16 bayt |
| 2 | 1 | 2 | 2 | 32 bayt |
| 32 | 1 | 32 | 32 | 512 bayt |
| 4.096 | 1 | 4.096 | 4.096 | 65.536 bayt |

Kontrol havuzları dolduktan sonra sabit kaldı. Yeni adres başına bir ek kayıtla 4.096 adresli seride ilk ve son örnek arasında +4.095 kayıt görüldü. Bu dizide 64 bit test programının tablo verisi döngü başına 16 bayt arttı. Aynı makinede 32 bit C++ başlıkları bulunmadığı için bu sayı 32 bit ürüne taşınamaz. Bayt cinsinden gerçek işlem belleği artışı, MiB/dakika ve kullanıcı kaybı ölçülemedi. İzlenen adres kümesi sabit kaldığında büyüme de duruyor. Bu nedenle sürekli ürün kaçağı sınıfına alınmadı. Oyun içindeki sıklık bilinmeden P1 veya P2 kararı verilmedi. Aygıtın tekrar yaratıldığı bir Windows oturumunda benzersiz kimlik sayısı, tablo kapasitesi ve süreç özel belleği birlikte kaydedilmeli.

~~~bash
python3 -IB tests/lemmylevni2/dx9_intervals222.py > intervals.csv
~~~

Eş kaynak parçasının SHA-256 değeri `da2f407999527090a45451c751f5d64f9661834b7dad3d15fe0e323ef0262a17`. Yerel CSV özeti `17d303c01a31939deff89bb856e536bce17f13626a7024b2d6c0725e75179926`.

## DX9-RESET-01 · Önceki sürümdeki davranışlar · N dışında

[Ortak CPU testi](../../../tests/lemmylevni2/dx9_reset222.py) gerçek [Drop](../../../tools/dx9-x86/bridge.h#L1011-L1023), [Ensure](../../../tools/dx9-x86/bridge.h#L1107-L1172), [Answer](../../../tools/dx9-x86/bridge.h#L1382-L1415) ve [Host::Build](../../../tools/dx9-x86/host.cpp#L172-L303) gövdelerini alıyor. Sürücü ve D3D nesneleri benzetiliyor. 1.024 geçiş, iki aktarım yöntemi ve kasıtlı yanlış yanıtlar dahil. g++ C++20 -O1, ASan ve UBSan. İlk korumalı işlemlerde LeakSanitizer ptrace nedeniyle çalışmadı. Aynı komutlar denetleyici kapatılmadan bu sınırın dışında yinelendi.

| Beklenti | 2.1.21 başarısız | 2.1.22 başarısız |
|---|---:|---:|
| Aynı boyut yeniden bağlanırken geçmiş bir kez sıfırlanır | 257 | 0 |
| Boyut değişmeden önce bağlı görünüm bırakılır | 1 | 0 |
| Eski nesle ait kare ve bırakma yanıtı reddedilir | 2 | 0 |
| Yinelenen ya da geçersiz yüzey tanımı reddedilir | 8 | 0 |
| Toplam, 4.628 kontrol | 268 | 0 |

Bu rakamlar hata adedi veya gerçek oyun kilitlenme oranı olarak kullanılamaz. Özgün 2.1.22 test dosyasını iki ayrı sabit kaynak kökünde şöyle çalıştırın.

~~~bash
python3 -IB tests/lemmylevni2/dx9_reset222.py --root "$ROOT222"
python3 -IB tests/lemmylevni2/dx9_reset222.py --root "$ROOT221"
~~~

## Zamanlama denetimlerinin doğrulaması

[Aralık incelemesinin](DX9.md) yanında iki sürümde aynı [latency219.cpp](../../../tests/latency219.cpp) ve [latency220.cpp](../../../tests/latency220.cpp) C++20 -O2 ile derlendi. Her denemede ilgili sürümün Latency219.h dosyası kullanıldı. latency219 genel yüklerinde tohumlar 5, 6, 7, geçişlerde 5. latency220 çizelge ve eşik taraması deterministik.

| Çalıştırma | Çıkış, 2.1.22 / 2.1.21 | Gerçek süre, saniye | Sonuç |
|---|---|---|---|
| latency219 | 0 / 0 | 40 / 56 | Tüm genel kontroller geçti |
| latency220 | 0 / 0 | 1'den kısa / 1'den kısa | 6.000 denemede takılma yok, 2.991.000 benzetim karesi |
| latency219 answer | 1 / 1 | 41 / 37 | İstenen olumsuz kontrol, 53 başarısız doğrulama |
| latency219 two | 1 / 1 | 57 / 42 | İstenen olumsuz kontrol, 93 başarısız doğrulama |

Süreler derleme hariç, saniye çözünürlüklü kabuk sayacından gelir. Her testin standart çıktısı iki sürümde birebir eşleşti. Bu sürelerden ürün performansı sonucu çıkarılamaz.
