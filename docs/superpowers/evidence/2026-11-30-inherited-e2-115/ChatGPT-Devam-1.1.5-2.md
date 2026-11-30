# Lemmylevni 1.1.5: devam talimatı 2 (yeni sohbet)

Önceki iki sohbet uzunluk sınırı yüzünden salt okunur hale geldi. Bu sohbette işe kaldığın yerden devam ediyorsun. Ekte iki dosya var:
- `ChatGPT-Talimat-Lemmylevni-1.1.5.md`: iş emrinin tamamı. Tek geçerli tasarım bu belge; olduğu gibi uygula.
- Bu dosya: nerede kaldığın ve nasıl devam edeceğin.

Önceki sohbetin çalışma ortamı artık yok. Yerel dosyalara ve önbelleğe alınmış derleme araçlarına güvenme. Her şeyi GitHub'daki kayıtlı durumdan yeniden kur.

## 1. GitHub'daki kesin durum (Claude 19:05'te doğruladı)

Depo: `temelturhandestanoglu-beep/lemm-v1-`. Sahibi kullanıcıdır; 1.1.5 iş emri kapsamındaki GitHub işlemlerine
açık izni vardır.

| Dal | Commit | İçerik |
|---|---|---|
| `kaynak/1.1.4` | `e5013a88ee12281b31d363ab5cf0125ae170d9ec` (ağaç `180d3ca8…`) | 1.1.4 kaynağı; Claude açtı |
| `ana` | `70125681a9b86d001f14c189649eb813e3ab1c4e` | README 1.1.4; **dokunma** |
| `work/lemmylevni-1.1.5` | `9ae86940869b3f30f6a79b954d5558e576a3ef60` | K0 → V1 → E1 → E2 |
| `work/lemmylevni-1.1.5-yamalar` | `834055e2…` | `0001-K0` … `0004-E2` + `series` + `SHA256SUMS` |

Tamamlanan maddeler; yeniden yapma:
- **K0** TAMAM (`6ea05c40`).
- **V1** TAMAM (`2084849e`). Farklar derleme damgasından ve derleme klasörü yolundan; PE dışı tam eşitlik yok.
- **E1** TAMAM (`cb755cac`). `test_f5_thresholds_menu115.py` 5/5.
- **E2** TAMAM (`9ae86940`).
  - Üretim kodu iş emriyle satır satır aynı.
  - `test_f5_auto_ffx115.py` geçti: 5 sözleşme, birim testi, kapalı eşitlik 68/68.
  - `test_present_guide_safety.py` geçti.
  - `0004` yaması GitHub'a tam yüklendi; SHA-256 tutuyor. Yamayı `cb755cac` üstüne uygulayınca ağaç `42f59769`
    oluyor, uzakla aynı.
  - Claude bu testlerin hepsini `9ae86940` üzerinde ayrıca çalıştırdı.

Sıradaki: **E3**. Henüz başlanmadı.

## 2. Ortamı yeniden kur (kod değiştirmeden)

1. Depoyu klonla. `work/lemmylevni-1.1.5` dalını `9ae86940` noktasında çıkar. Şunları doğrula:
   - `git rev-parse HEAD` = `9ae86940869b3f30f6a79b954d5558e576a3ef60`.
   - `git merge-base --is-ancestor e5013a88ee12281b31d363ab5cf0125ae170d9ec HEAD` başarılı.
   - `work/lemmylevni-1.1.5-yamalar` dalındaki `0001–0004` yamalarının `From` satırlarındaki kimlikler
     `6ea05c40…`, `2084849e…`, `cb755cac…`, `9ae86940…` ile aynı ve `SHA256SUMS` tutuyor.
   - Uyuşmazlık varsa dur ve raporla.
2. Sabit araç zincirini 1.1.4'teki gibi kur: `packaging/toolchain/README.md`, `bootstrap-pinned.py` (LLVM 20.1.2,
   xwin 0.10.0, DXC 1.9.2609, VS manifest 17.14.44). Ek olarak x86 proxy ve host için mingw-w64 GCC 13 gerekir
   (`tools/dx9-x86/build-dxgi-depth-mingw.sh`).
3. Taban CPU koşusu: `9ae86940` üzerinde bütün CPU gruplarını bir kez koş; E2'nin eklediği test de dahil. Hepsi
   geçmeli; bu E3'ün kıyas tabanıdır. Disk dolmasın diye her grup bitince o grubun derleme çıktısını sil;
   yalnız sonuç JSON'larını ve günlükleri tut.
   - Hepsi geçmiyorsa kod değiştirme. Hangi grubun neden kırıldığını raporla; ortam farkıysa düzelt.

## 3. Devam sırası

**E3 → E4 → E5 → D → Rapor.** İş emrindeki satırlar aynen geçerli. Şunlara dikkat:

- E3'ün kapalı-eşitlik tabanı `9ae86940`'tır.
- E3, ölçüm sayaçlarına `GlInputWait` ve `GlInputLate` ekler. E2 `F5AutoFfx` sayacını zaten ekledi; sıra
  `..., Stall, F5AutoFfx, GlInputWait, GlInputLate, Count` olmalı.
- E4, `DxgiX86SharedFence` Config alanını ekler. E5 bu alanı yeniden eklemez.
- Her madde bitince:
  1. Commit'i `work/lemmylevni-1.1.5` dalına gönder.
  2. `git format-patch` çıktısını `work/lemmylevni-1.1.5-yamalar` dalına `000N-...patch` olarak ekle;
     `series` ve `SHA256SUMS` dosyalarını güncelle.
  3. Uzak commit ve ağaç kimliğini geri okuyup yerelle karşılaştır.
- **Gönderim yolu:**
  - Normal `git push` için kimlik bilgisi yok. Giriş bekleme ve kullanıcıdan şifre ya da token isteme.
  - Önceki sohbetteki gibi bağlı GitHub API'sini (Git Data API: blob → tree → commit → ref güncelleme) kullan.
  - Force kullanma; ref yalnız ileri gider.
  - Yerelde ürettiğin commit kimliğiyle uzaktaki birebir aynı olmalı. Değilse o maddenin yaması yine de
    yedeklenir, ama uyuşmazlık rapora yazılır.
- **Sen yapma:**
  - `kaynak/1.1.5` dalını sen açma; en sonda Claude açacak. Sen son commit ve ağaç kimliğini raporla.
  - `ana` dalına dokunma.
- **E5 zorunlu testleri:** host fixture'ı kurulamazsa E5'i "YAPILMADI" yaz ve geri al. Kısmi E5 pakete girmez.
- **D (paket):**
  - 1.1.4 paketi (`Lemmylevni-1.1.4-Tam.zip`, SHA-256 `1cf57a85…bf95faab`) release'ten indirilir; değişmeyen
    dosya karşılaştırması buna göre yapılır.
  - Derlemeyi sabit bir klasör yolunda yap (ör. `/workspace/lemmylevni-src`) ve bu yolu kanıta yaz. V1'in
    bulduğu yol farkı ileride tekrar etmesin.
- **Takılırsan:** bir madde 2 denemede kabul edilmezse geri al, rapora yaz, sonrakine geç. Saat sınırı yok.


## 3a. Sohbet ve kanıt boyutu (iki sohbet bu yüzden kilitlendi)

- Uzun çıktıları sohbete basma. Derleme ve test çıktısını dosyaya yaz, sohbette yalnız özet satırını göster.
  Ara durumları birkaç kelimeyle bildir.
- Kanıt dosyalarını küçük tut. E2'nin yaması 14,8 MB'tı; bunun neredeyse tamamı kanıttı.
  - Bütün kaynak ağacının hash listesini (`source-before.json`, `source-after.json`) commit'leme. Yalnız değişen
    dosyaların hash'lerini ve ağaç kimliğini yaz.
  - Tek bir kanıt dosyası 200 KB'ı geçmesin; bir maddenin bütün kanıtları toplam 2 MB'ı geçmesin.
  - Daha büyük günlükleri sıkıştırıp release'e ek dosya olarak koy; depoya yalnız SHA-256 değerlerini yaz.
- Her madde biter bitmez commit'i ve yamayı GitHub'a gönder, sonra uzaktan geri okuyup doğrula. Bunu yapmadan
  sonraki maddeye geçme. Sohbet kilitlenirse en fazla yarım kalan bir madde kaybolur.

## 4. Rapor biçimi (sonda)

- K0, V1, E1, E2: önceki sohbetlerden devralındı, commit kimlikleriyle.
- E3–E5 her biri için:
  - TAMAM / YAPILMADI / GERİ ALINDI ve bir cümle,
  - RED / GREEN / kapalı-eşitlik test sayıları,
  - commit kimliği ve yama dosya adı.
- D:
  - release bağlantısı ve dört dosyanın SHA-256'sı,
  - 1.1.4'e göre aynı / değişen / eklenen / silinen dosya sayıları,
  - `kaynak/1.1.5` için son commit ve ağaç kimliği.
- Windows, GPU ve oyun testi yapılmadı. Hiçbir madde için "çalışıyor" deme.
