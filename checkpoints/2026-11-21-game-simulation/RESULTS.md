# Lemmylevni — oyun akışı simülasyonu

## Doğrulanan sonuç

21 Kasım 2026 tarihli Windows R3 çalışmasında kısa senaryolar ve beş dakikalık uzun oturum tamamlandı. Dört çocuk süreç sıfır koduyla çıktı; zaman aşımı olmadı. GitHub Actions üzerindeki doğrulama kayıtları yerelde yeniden üretildi. Daha sonra eklenen sıkı seri çağrı denetimi, aynı ham kayıtların 16.855 görüntü Present çağrısını da kabul etti.

Bu bir D3D12 WARP yazılım uygulamasıdır. Gerçek üretim sağlayıcısı, swapchain köprüsü ve seçilmiş fabrika/Present gövdeleri kullanıldı. NGX sınırında testin sahip olduğu deterministik çizim arka ucu vardır. Özel Daniel host/model, RX 9070 XT, gerçek oyun ve fiziksel ekran kabulü açık kalır. Ürün ZIP'i veya final release üretilmedi.

### Uzun oturum

| Ölçüm | Sonuç |
| --- | ---: |
| İlk ve son tamamlanmış grup arası | 300,054716 saniye |
| Kaynak kare / grup | 4.205 |
| Sentetik ara kare | 12.615 |
| DXGI tarafından kabul edilen görüntü Present çağrısı | 16.820 |
| 2×, 3×, 4×, 5×, 6× grupları | Her çarpanda 841 |
| Grup başlangıcı hedefi | 50 ms |
| En uzun gruplar arası boşluk | 75,174 ms |
| Hedefin üstündeki toplam boşluk | 1.036,945 ms |

| Süre (ms) | p50 | p95 | p99 | En yüksek |
| --- | ---: | ---: | ---: | ---: |
| Grup işi | 57,781 | 111,1074 | 127,2496 | 185,443 |
| Tamamlanmış gruplar arası | 65,8375 | 111,89875 | 127,50725 | 185,501 |
| Native DXGI Present çağrısı | 0,258 | 0,321 | 0,41181 | 64,163 |
| Üretim wrapper Present çağrısı | 0,260 | 0,323 | 0,41581 | 64,168 |

50 ms hedefi her grupta sağlanmadı. Grup işi; WARP çizimini, test NGX çağrılarını, her görüntü için GPU belleğinden geri okumayı, fence beklemesini ve sunumu içerir. Bu süreler bu test düzenini tanımlar. RX 9070 XT oyun performansına veya giriş gecikmesine çevrilemez.

## Gerçek Windows senaryoları

- Aynı nesilde ilk gerçek, TEST olmayan S_OK sunumundan önce Evaluate reddedilir. İlk hatanın süreç genelindeki kalıcı davranışı iki zincirde sınandı.
- Enjekte edilen Evaluate hatasından sonra arka uç yeniden çağrılmadı; hata iki zincirde de korundu.
- TEST gerçek native çağrıya giderken hazırlığı açmadı. DO_NOT_WAIT kilit reddi native sunuma gitmedi.
- 2×–6× grup sırası, MultiFrameCount/Index, kaynak/çıktı kimliği, DIRECT kuyruk eşliği ve iki fiziksel backbuffer indeksi denetlendi.
- 320×180 → 640×360 → 320×180 geçişleri, yeni nesil hazırlığı ve yeni boyutlu kaynaklar doğrulandı.
- Pencere küçültüldü ve geri açıldı. Küçültülmüş durumdaki Present1 S_OK döndü; bu fiziksel görünürlük kanıtı değildir.
- A zinciri kapandıktan sonra B kendi kuyruğuyla 4× grubu tamamladı.
- Kısa sağlıklı akışta 8 grup / 29 görüntü tamamlandı. On tam P3 kaydı piksel piksel doğrulandı. HTML'deki on PNG, bu RGB baytlarının kayıpsız dönüşümüdür.
- Ham sağlıklı izi değiştirip hash'ini yeniden hesaplayan dört negatif kontrol; erken TEST hazırlığını, yanlış paket indeksini, yanlış nesli ve yanlış üretilen pikseli reddetti.

## Bulunan ve giderilen test hataları

R1 (`44853682549`) sağlıklı süreçte 2173 koduyla kesildi. Son kalıcı kayıtta iki grup ve beş görüntü vardı. Günlüklerin tamponlanması nedeniyle sonlandıran çağrı ve neden belirlenemedi. R1 kanıtı korunur.

R2 (`44855113255`) iki resize ve 2×–6× akışını tamamladı. A kapanmadan hemen önce D3D12, 921 numaralı ciddi iletide GPU işi sürerken bir kaynağın son kez bırakıldığını bildirdi. Tam Release çağrısı belirlenmedi. Test sürücüsünün her zinciri kapatmadan önce son Present sonrasında kendi DIRECT kuyruğunu ayrı bir fence ile beklemesi sağlandı. Aynı kural resize öncesine de uygulandı. Bekleme 10 saniye ile sınırlı; hata başarıya çevrilmez. R3'te bu akışlar tamamlandı. Üretim dosyaları değiştirilmedi.

İncelemelerde doğrulayıcının boş zamanla 300 saniyeyi doldurabilmesi, sabit backbuffer indeksini kabul etmesi ve tek çağrıya olay aralığından uzun süre atanabilmesi engellendi. Son zaman denetimi eski R3 manifestini değiştirmez: orijinal dondurulmuş doğrulayıcı CI makbuzunu eşler, yeni denetleyici aynı ham izleri ikinci kez doğrular. İki kod hash'i raporda ayrı tutulur.

## Grafik hata kayıtlarının sınırı

D3D12 ciddi hata callback'i başarıyla kaydedildi ve ciddi hata bildirmedi. Saklanan DXGI iletilerinde ciddi hata görülmedi. Uzun oturum sonunda DXGI kuyruğunda yalnız son 1.024 ileti vardı; tamamı 820 numaralı optimize clear değeri uyarısıydı. Silinen ileti sayısı bu kayıt biçiminde ölçülmedi. Bütün oturum için kayıpsız sıfır DXGI hatası iddiası kurulmaz. Sonraki somut görev, ciddi DXGI iletileri için depolama filtresi ve kaybolan ileti sayaçlarını kanıta eklemektir.

## Tamamlayıcı CPU zaman çizelgesi

31 üretim dosyasından 34 aralıkla kurulan sanitizer etkin senaryoda 162 olay ve 17.065.000 **sanal** mikrosaniye doğrulandı. Seed 21 tekrarında ham iz aynıydı; seed 22 farklı geçiş sırası üretti. Gerçek üretim başlığındaki 500 ms sınırı değiştirilince derleme ve süreç başarıyla tamamlandığı hâlde davranış doğrulayıcısı reddetti. ASan ve UBSan bu senaryoda hata kaydetmedi. LeakSanitizer ortam kısıtı nedeniyle kapalıydı. Bu sanal süre Windows oturum süresine eklenmez.

## Kimlikler ve yeniden doğrulama

- Üretim: `0682aaf702b94386e37fbe94720b37cd69c7f7ad`, ağaç `f644d8640f68550d35feaeda20dc6502c3995261`.
- Windows R3 için dondurulmuş simülasyon kaynağı: `dc62920a5bff8eb5d5e53869b7fcd6869f4c7ed6`, ağaç `3702aa0346106319750a4c5b47d7c19fc88452f6`.
- Hosting: `fa13bd844514fdb43e6a4f6bd80723ad7127a54f`. İş: `136696879053`.
- [Windows R3 çalışma kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44855582967).
- Orijinal doğrulayıcı SHA-256: `178d50ac1067c0062b6126e68815eb3c880fb3ae8a34779bc25e6c0aea95769c`.
- Ek yerel denetleyici SHA-256: `d36bba0146fa7f208b39f1378eac1dd0bc9f0f013206b77e7a78decce2359092`.
- R3 ham iş günlüğü SHA-256: `67b8185ad3570f25cf994725bfae4e005f70b2dd997900c76b7260d0e13549de`.
- Tam dışa aktarım: 37 UTF-8 metin dosyası, 23.814.331 bayt. Tüm boyutlar ve hash'ler doğrulandı. PE dosyaları koşucuda kaldı; yalnız hash'leri saklandı.
- Windows-2025 imajı: `win25-vs2026 / 20261116.315.1`. İşletim sistemi kaydı `Microsoft Windows 10.0.26100`, iki CPU. Bu kayıt Windows 11 donanım kabulü değildir.

Rapor komutu:

```sh
python3 -B tests/game_simulation/report/build.py \
  --evidence RESTORED_R3_EVIDENCE \
  --native-verifier TRUSTED_FROZEN_PAYLOAD/ci/game-simulation/verify.py \
  --out NEW_REPORT_DIRECTORY \
  --timeline TIMELINE_DIRECTORY/results.json
```

HTML ve JSON yalnız bütün doğrulamalar geçince birlikte yayımlanır. Gerçek PNG baytları ve seçici davranışı kontrol edildi. Bu ortamda tarayıcı görüntüleme soket hatasıyla engellendi; masaüstü ve mobil yerleşimin tarayıcıdaki görünümü gözlemlenmedi.
