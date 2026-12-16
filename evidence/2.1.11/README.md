# Lemmylevni 2.1.11 · Sürüm doğrulaması

17 Aralık 2026 · [Kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/a2fa180418eae5878f8be6e240159ff23c08016c) · [2.1.10 ile farklar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/637b9f0336e16de3ee396d0020b5d48096d554e8...a2fa180418eae5878f8be6e240159ff23c08016c) · [Derleme ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49900232399) · [Yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49905600329)

**Neyi doğruladık?** Kısa geçişte hazır NR ağının tekrar kullanılabildiğini, yinelenen işlemci işinin azaldığını ve belirli görüntü hatalarının sentetik sahnelerde küçüldüğünü ölçtük. Fiziksel RX 9070 XT ile yeni bir oyun oturumu yapılmadı. [2.1.10 oyun raporundaki](../2.1.10/oyun-analizi/README.md) kare süreleri bu sürümün sonucu değildir.

## NR, işlemci ve model hazırlığı

| Senaryo | 2.1.10 | 2.1.11 | Yorum |
|---|---:|---:|---|
| Altı kırpılmış çağrı ve üç normal çağrıdan sonra bantların geri gelmesi | Yeniden hazırlık | Hazır ağ | Giriş biçimi, zamanlama ve GPU kontrolleri geçerse bir defa |
| Black Flag Resynced kaydından 7.614 karede tekrarlanan tanı çağrısı | 60.912 | 7 | Kaynak envanterinde iki tarafta da 60.912 güncelleme |
| Aynı NR atlama nedeninin 500.000 tekrarında bellek tahsisi | 500.000 | 0 | Tanı kodu tek başına ölçüldü |
| Model sabitken 100.000 çağrıda hazırlık kilidi alımı | 200.000 | 100.000 | Yalnızca bu kilidin alınma sayısı ölçüldü |
| İki yeni tensörlü örnekte büyük bellek tahsisi | 6 | 3 | Çıktı baytları eşleşti |
| A → B → A sırasında geçersiz B modelinin etkinleşmesi | 1 | 0 | A için ikinci hazırlık da önlendi |

**Geçişin sınırı.** İlk kırpma en çok sekiz çağrı sürer. Aynı yükseklik en çok 12 çağrı ve 500 ms içinde tekrar gelmelidir. Son 32 ölçüm ile güncel GPU yükü, kare ritmi, ağ ve ızgara uygunluğu yeniden değerlendirilir. Eski görüntü kopyalanmaz. Kaynak 30 FPS ise 2× kullanımında da karar 30 gerçek kareye dayanır.

**Kayıt tekrarı.** Eski kaydın boyut, biçim, kare kimliği ve bağlama bilgileri yeniden oynatıldı. Temizleme satırında bulunmayan yaşam döngüsü bilgisi testte modellendi. 7 değeri bu tekrardaki tanı çağrılarının sayısıdır. İkinci kısa kayıttaki altı farklı etiketin altısı da korundu. İsteğe bağlı dosya testi log211.py, tekrarların yoğun olduğu kayıtlar için en az %95 azalma arar. Altı olayın hepsi farklı olduğu için bu kayıt o koşulu geçmedi. Bu kısa örnek ayrıca her bir ilk kaydın yazılmasını zorunlu tutan bir kontrolle sınandı.

**İlgili testler** · [Süreklilik](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a2fa180418eae5878f8be6e240159ff23c08016c/tests/continuity211.cpp) · [Streamline](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a2fa180418eae5878f8be6e240159ff23c08016c/tests/lemmylevni2/log211.py) · [Kapanış ve dönüş](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a2fa180418eae5878f8be6e240159ff23c08016c/tests/lemmylevni2/switch211.py) · [Model hazırlığı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a2fa180418eae5878f8be6e240159ff23c08016c/tests/lemmylevni2/model211.py) · [Model değişimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a2fa180418eae5878f8be6e240159ff23c08016c/tests/lemmylevni2/network_switch.cpp.in)

## Görüntü kalitesi

Windows WARP aynı girdilerle eski ve yeni gölgelendiriciyi çalıştırdı. 1440p ve 2160p denetimlerine ek olarak aşağıdaki küçük sahneler belirli hataları ayrı ayrı sınadı.

| Sentetik 8 bit SDR deneyi | 2.1.10 | 2.1.11 |
|---|---:|---:|
| İki ani dönüşte eski karenin en büyük etkisi, 255 üzerinden | 3,457 | 0,033 |
| Karanlık alan toparlandıktan sonra ölçülen değer, hedef 5 | 8,389 | 5,000 |
| HUD kenarı taşındığında eski konumdaki değer, hedef 70 | 103,97 | 69,98 |
| Renk örneklerinde ortalama ton açısı hatası | 11,76° | 7,82° |
| Aynı örneklerde en büyük parlaklık kayması, 255 üzerinden | 0,444 | 0,363 |

Parlak kenar testinde üç yüzey biçiminde toplam 72 sentetik örnek kullanıldı. Bunların 24’ü yapay parlak çizgi, 48’i tekil parlama, gerçek kenar ve genel aydınlatma değişimi kontrolleriydi. Kalan en yüksek yapay parlaklık FP16 ve R11G11B10 için %46,88, RGBA8 için %44,44 oldu. Alfa ve görüntü dışı dolgu alanı korundu. Sekiz sentetik kask örneği de geçti. Bu oranlar tek bir oyundaki hale azalmasını göstermez.

[SDR, HUD ve renk karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a2fa180418eae5878f8be6e240159ff23c08016c/arastirma/renk/sahne/quality211.py) · [Parlak kenarlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a2fa180418eae5878f8be6e240159ff23c08016c/tests/lemmylevni2/halo211.py) · [Kask örnekleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/a2fa180418eae5878f8be6e240159ff23c08016c/arastirma/renk/sahne/halo210.py)

## Kullanım

İşlemci ve model değişiklikleri otomatik çalışır. Deneysel süreklilik koruması ve parlak kenar filtresi isteğe bağlıdır. Eski oyunlarda yeni geçmiş denetimi için sabit bölgelerde titreşim azaltma ile en az bir SDR sahne seçeneği birlikte etkin olmalıdır. [Ayarların konumu ve uyumluluk](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/lemmylevni-2.1.11/lemmylevni/OKU.md)

## Paket doğrulaması

- [Değişen dosyalar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/637b9f0336e16de3ee396d0020b5d48096d554e8...a2fa180418eae5878f8be6e240159ff23c08016c) arasında NR geçişlerini yöneten Continuity.h ve AmdBridge.cpp, MochizukiNrRuntime.cpp, Streamline_Hooks.cpp ve görüntü filtrelerinin bulunduğu GoruntuKoruma.h yer alır. Üretim kodundaki değişiklikler [ilk çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/476c5fc3278c65153541238a948e6a253a629948) ve [derleme ile test düzeltmeleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/a2fa180418eae5878f8be6e240159ff23c08016c) olarak kaydedildi.
- [Tek tam kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.11/Lemmylevni-2.1.11-Tam-Kurulum.zip) içinde 1.605 dosya ve tek başlatıcı KUR.bat bulunur. Kurucu, 863 eş dosyayı doğrulanmış içerikten yeniden oluşturur. Kurulan 2.468 dosyanın 2.455’i aynı kaldı. 13 dosya değişti. İki Mochizuki modeli dahil 2.088 NR veri dosyası ve üç hazır kare üretimi bileşeni 2.1.10 ile aynıdır. OpenFG ve OpenSR aynı kaynak sürümünden yeniden derlendi. Bu iki derlemenin ikili dosya özetleri farklıdır.
- 142 Windows kurucu kontrolü geçti. x86 ve x64 güncelleme ve onarımlarında ayarlar bayt bayt korundu. VSync, gecikme, kuyruk, çarpan ve FPS sınırı değişmedi.
- [Biçim denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49900232434) başarısız. 2.1.10 ile aynı 61 dosyada aynı 19.800 uyarı bulundu. Değişen satırlarda yeni uyarı yok.
- ZIP için SHA-256 değeri `533547a2b967251f7005292162ab3c52fb5368608357e2a07c6b23758b468f34`. Dosya listesi özeti `a8ebf02bc6d7a32d3d560281bd3bb6da295317dd498aef4eb2ef5634f136a48a`.

Oyundaki takılmaların tümü aynı kaynaktan gelmez. Oyun motorunun shader derlemesi ve veri aktarımı bu testlerle kapsanmıyor. Fiziksel kartta ilk model hazırlığının kaç saniye kısaldığı, en yavaş %1’lik karelerin ortalama hızı ve giriş gecikmesi henüz ölçülmedi.
