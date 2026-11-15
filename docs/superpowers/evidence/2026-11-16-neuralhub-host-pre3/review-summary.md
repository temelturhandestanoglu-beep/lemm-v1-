# Bağımsız inceleme kaydı

## NGX çağrı köprüsü

İnceleyen: `daniel_mfg_feasibility`; kaynak yazarı farklı ajandır. İnceleme salt okunurdu, testleri yeniden çalıştırmadı. Açık P0/P1/P2 bulgu raporlanmadı.

- `DanielNgxBridge.h`: `0e52ed9a63f90c20c8e8a321b27caa499b5de5c347d44a06e83acb027ca5357b`.
- `daniel_ngx_bridge.cpp.in`: `5abac5d98379f9595a88feb8d65a9dba93f402ce259fb258587c40721ac5c738`.
- `test_daniel_ngx_bridge.py`: `10314d2987ea85888fb5093949942cfdc5ba0b8c6b2d171a5d1e76818ae06d87`.

Kontrol edilen sınırlar: public core typedefleri; host-owned capability nesnesi; caller nesnesini Destroy'a göndermeme; bilinmeyen kapasite; FG dışı feature reddi; native handle ve caller pointer'ının korunması; cleanup ve shutdown hatasını gizlememe. Testlerin sahte DLL/GPU sınırı açık; 18 yeni CPU ve 89 mevcut Custom regresyon sonuçları ayrı çalışma kayıtlarına dayanır.

Owner'ın gelecekte tamamlaması gereken işler: modül/device/handle ömrü, çağrı serileştirme, wrapper-native callback çözümü, provider değişiminde eski capability değerlerini taşımama, gerçek host callback ABI'si, loader/hook izolasyonu ve sunum. Bu header henüz ürün seçimine bağlı değildir.

## Windows x64 tanılama aracı v2

İnceleyen: `daniel_parameter_adapter`; kaynak yazarı farklı ajandır. Kaynak, metadata ve gerçek dosya hash'leri salt okunur incelendi; EXE/host çalıştırılmadı. Son kaynakta açık P0/P1/P2 kalmadı.

- Kaynak SHA-256: `cd3230b14440f12f6ddef4322398df7ad01660dae5c1758f1ba2de9196de39ec`.
- EXE SHA-256: `88a99df735849159cb6133432a9b4372dfd9b4f66b3b4044b106ca2ec445b1d6`, 145.408 bayt.
- `v2-build-result.json`: `bc7aa5d8ee188e2958154bb880a5a9845550b91556116c74e4c153c3e959e4a8`.

Kapatılan somut P2'ler:

1. Capability/callback C ve virtual yüzlerinin uyuşmaması artık exit 23 üretir.
2. C Get sonucu virtual çağrıdan önce ayrı flush edilir; SEH hangi yüz/anahtarda kaldığını korur.
3. Double örnekleri float daraltmasını yakalar; pointer kontrollerinin null-only kapsamı açık yazılır.

Kök incelemesinde ayrıca Windows Unicode argv, aynı key/değer nedeniyle Set no-op'un testten kaçması ve ilk AMD adapter yerine fiziksel/VRAM'a göre seçim düzeltilmiştir. ApplicationID mevcut OptiScaler sabitidir; atanmış NVIDIA ID'si olduğu iddia edilmez.

Açık P3: `wideQuote` çok uzun UTF-16 yolda 32.768 baytlık UTF-8 tamponunu aşabilir; bu uç durumda yol boş/eksik kaydedilebilir. Normal uzunlukta Türkçe yolları engellemez. Bu tanılama sınırlaması build metadata'sında yer alır; yeni bir oyun/ABI başarısı veya arızası değildir.

İnceleme, Init/capability çalıştı veya MFG üretildi sonucu değildir. İlk Present, gerçek FG Create/Evaluate, foreign Create/Evaluate parametre kabulü, GCS çağrı ABI'si, hook izolasyonu, Mochi/SR korunumu ve oyun performansı açık doğrulamalardır.
