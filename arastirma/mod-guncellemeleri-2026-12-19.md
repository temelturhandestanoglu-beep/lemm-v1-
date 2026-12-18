# Modlarda son bir hafta (12–19 Aralık 2026) ve Lemmylevni'ye etkisi

Yöntem: depoların git geçmişi (blobless, son 60 commit, bütün dallar), yayın sayfaları ve haber derlemeleri. mochi'nin GitLab'ına bu ortamdan git ile erişilemedi (vekil 403); GitLab etiket sayfasının 10 Aralık önbelleği kullanıldı. Daniel ve lmxxf kapsam dışı. Hiçbir kod alınmadı.

## Bu hafta hareketsiz olanlar

| Proje | Son sürüm | Not |
|---|---|---|
| OpenNR-OptiScaler (MatheusFerreiraS) | v0.7.2-opennr, 8 Aralık | Lemmylevni zaten bunun üzerinde. Hiçbir dalda 12 Aralık'tan sonra commit yok. |
| OpenNR-Installer / OpenNR-ReShade (zmodelerlover) | 1.0.2 ve 0.8.0, 8–9 Aralık | ReShade yolunda RX 7000/6000 için mochi, oyun başına runtime seçimi, deneysel foveated. |
| mochi DLSSNR-AMD (GitLab) | 0.1.1-alpha-hotfix, 7 Aralık | Çekirdeği Lemmylevni 2.0.2'de alındı (`third_party/mochizuki/UPSTREAM.md`). Sonrası görülemedi. |
| OptiScaler-NR (wilsjo2) | v0.10.3.3, 8 Aralık | — |
| DLSSNR-RDNA3, FoveatedDLSS5, DLSS5-Reshade-AIO, Dagherbou, GViana | Eylül–Kasım | — |
| Intel XeSS SDK / FidelityFX SDK / Streamline | v3.0.2 (Temmuz) / v2.4.0 (Ekim) / v2.14.16 (Ekim) | XeFG ve FSR tarafında yeni SDK yok. |

## Bu hafta hareketli olanlar

### Upstream OptiScaler (GPL-3.0, Lemmylevni'nin atası) — 39 commit, 12–18 Aralık
- `d8fdb43` (#1296): Dx11wDx12 köprüsünde XeFG'nin swapchain'i, XeFG kendi bağlamını yok etmeden önce bırakılıyor. XeFG, swapchain'ine referans kalırken bağlamını yok etmiyor (POINTER_STILL_IN_USE). Lemmylevni'de `Dx11wDx12SC::Release()` önce `fg->ReleaseSwapchain()` çağırıyor, `_fgSwapChain` ise sonra yıkıcıda bırakılıyor: aynı durum bizde de var. DX9 ve DX11 köprü oyunlarının (WaW, CoD2, BO2) yolu. Dosya `fg-korunan.txt` listesinde değil. DX9 host'un temiz kapanmamasıyla ilgisi olabilir (doğrulanmadı).
- `406632e` (#1354): Dx11wDx12 kuyruğunun FG swapchain'i kurulurken korunması. Lemmylevni'de eşdeğeri zaten var (`_insideFGSwapChainCreation`).
- Reprojection (fare/kamera ile kare bükme, 3. şahıs, kontrolcü, daha iyi doldurma) ve LatencyFleX 2: girişi DLSSG/Streamline FG ve oyunun Reflex işaretleri. Eski DX9 oyunlarında yok; şimdilik uygulanmaz.
- FSR 4 FG düzeltmeleri (Windows 10, RADV), FSR 4'e her geçişte ~10 MB paylaşılan bellek sızıntısı düzeltmesi (`8e62fa9`, OpenNR'nin yazarı), DLSSG çıkışı düzeltmeleri, OptiSharpen modelleri.

### AMDNR (3zwr1) — R31 Final (11–12 Aralık), R32 (15 Aralık, 16 Aralık'ta yenilendi)
- Native Frame Warp (DX12'de Reflex 2 benzeri geç kare bükme; yazarın ölçümü 1440p'de 0,28 ms), XeFG 2× zamanlamasının NR Reuse 2× için yeniden yazılması (~%72 daha az dalgalanma), MFG 3–6×'te 200 ms'lik Present takılmalarının ve 3–4×'te testere dişi kare sürelerinin düzeltilmesi, "güneş yanığı ten" koruması (R30 hotfix).
- Depoda yalnız şifreli bir manifest değişiyor (`AMDNR-MANIFEST-AESGCM-V1`); kaynak kod görünmüyor. Binary'leri "kaynağı doğrulanamayan binary" kuralına takılır. Yalnız fikir.

### TheAutomatic: RedOtter 2.3.1-alpha6 → 2.3.4 ve DLSSNR-AMD çatalı 0.1.1m2 → 0.1.1sp7 (12–17 Aralık)
- Çatal 8 Aralık'ta lisansını PolyForm Noncommercial 1.0.0'a çevirdi (`1ce3adb`). GPL-3.0 ile uyumsuz: kod alınamaz.
- Fikir olarak: D3D11 kopyalarının oyunun açık bıraktığı predication'dan korunması (sp7), D3D12'de kuyruklar arası kılavuz senkronu (`queue->Wait`), bölünmüş aktivasyon alanlarına ayrı tanımlayıcı tablosu, RenoDX D3D12 aşamasında RDNA4 doğrudan SRD'ler.
- D3D11 predication: Lemmylevni'nin 32 bit DXGI vekilinde (`tools/dx9-x86/proxy_dxgi.cpp`) kopya öncesi predication kapatılmıyor. Dosya `fg-korunan.txt` listesinde; değiştirmek Mustafa'nın onayını ister. BO2'nin predication kullanıp kullanmadığı bilinmiyor.

### Diğer
- NeuralAlias Nexus'ta yayımlandı (12 Aralık). 15 Aralık analizi geçerli: AMD'de yalnız FSR 3.1 yolu çalışıyor; değerli fikir HUD ayrımı.
- DLSS 5 Autopilot 3.0.0 (14 Aralık): başka runtime'ları kuran bir kurucu.
- AMD, kendi nöral render teknolojisi üzerinde çalıştığını 4 Aralık'ta doğruladı (pencere dışı, stratejik bağlam).

## Lemmylevni için sonuç

Bir sonraki ölçüm sürümüne eklenebilecek küçük işler:
1. `d8fdb43` (#1296) karşılığı: `Dx11wDx12SC::Release()` içinde XeFG'den önce kopya kuyruğunu bekleyip `_fgSwapChain`'i bırakmak; XeFG'nin bırakma sonucunu günlüğe yazmak. Korunan dosyaya dokunmaz.
2. (Onay gerekirse) 32 bit DXGI vekilinde kopya öncesi predication'ı kapatıp sonra geri koymak. Kendi kodumuz.

Ölçümden sonra değerlendirilecek fikirler:
- Frame Reuse açıkken kare zamanlaması (AMDNR'nin XeFG 2× + NR Reuse yaklaşımı; mochi 0.1.1'in Even frame pacing'i).
- Eski FPS oyunları için fare ile kare bükme (gecikme hedefi). Upstream Reprojection kodu GPL ve bizde eski sürümü var; XeFG köprü yoluna uyarlanması gerekir. Kenarlarda görüntü bedeli var.

Alınmayacaklar: TheAutomatic çatalının kodu (lisans), AMDNR binary'leri (kural), upstream LFX2 ve Reprojection'un olduğu gibi kullanımı (eski oyunlarda girdileri yok).
