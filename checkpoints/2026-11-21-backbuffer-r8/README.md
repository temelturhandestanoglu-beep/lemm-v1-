# Lemmylevni 2.0 — R8 gerçek DXGI backbuffer piksel testi

**Ürün sürümü veya kararlı/final kabul değildir.** Bu checkpoint, önceki R7/R6/R3–R5 kaynaklarını değiştirmeden yeni R8 test delillerini özel GitHub dalında korur.

[Gerçek Windows Server 2025/WARP R8 run 44909727075](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44909727075), job 136862755522, CI commit 23f20ac678863ead8d32bb266946f8f95aed32f0: **completed/success**. R1 [44909573400](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44909573400) başarısızdı: gerçek native smoke exit0 olmasına rağmen pre-Present fence olayına önceki döngünün etiketi yazılıyordu. R2, strict oracle'ı gevşetmeden yalnız render öncesinde mevcut cycle'ı işaretledi.

R8, iki ayrı WARP D3D12 DIRECT kuyruğuyla gerçek IDXGISwapChain3 backbuffer kaynaklarının mevcut indeksini alır; ClearRTV, bariyerler, CopyTextureRegion, READBACK ve tamamlanan fence sonrası **4 konumun RGBA8 değerlerini birebir karşılaştırır**. Sonrasında aynı swapchain Native Present çağrısını kullanır, R7'nin ayrı GPU kopya işi de devam eder. Bu, fiziksel ekrana görüntüleme değil, gerçek DXGI backbuffer'a kontrollü renk yazımı ve Present'e kadar kaynak kimliği/tampon bütünlüğü kanıtıdır. Tam kare/piksel eşliği değil; 4 örnek/kare.

Smoke: 12 döngü, 30 Present + 30 başarılı backbuffer piksel kontrolü, 16 resize, A emekli olduktan sonra B üç kez devam, 230 olay, exit0. Soak: 300.020 saniye, 23.919 döngü, **59.796 Present + 59.796 doğrulanmış backbuffer piksel kontrolü**, 31.892 resize, 5.979 B devamı, 446.482 olay, exit0. DXGI ve D3D12 ciddi mesaj/depolama kaybı 0, mesaj filtreleri/gerçek callback denetlendi. Bağımsız R8 oracle 10/10 bozulmuş senaryoyu reddetti; kasıtlı yanlış RGB testinde beklenen native exit17 görüldü.

### Geri oynatma / kimlik

Tam orijinal Windows job.log, job-log/part-001.txt–part-006.txt dosyalarında, 4.144.444 karakter olarak sıralı ve kayıpsız saklanır. Parçalar ve çalıştırılan test kaynakları Git blob SHA kimlikleriyle VALIDATION.json içindedir. 14 adet EVIDENCE_FILE makbuzu orijinal 14 dosyanın ham SHA-256 ve gzip SHA-256 değerlerini içerir. Kontrol için `python3 -B checkpoints/2026-11-21-backbuffer-r8/replay_ci_log.py` komutunu çalıştır. Bu replay gerçek Windows veya oyunu tekrar çalıştırmaz; tüm makbuzları, olay sırasını ve doğrudan test sonucunu tekrar inceler. Kaynak snapshot'ı sources/ altındadır; yalnız test/CI dosyalarıdır.

Son doğrulanmış üretim **0682aaf** değişmedi; Daniel/NeuralHub v0.10.0-pre.1 özel host/model dosyaları ve kullanıcı ayarları değiştirilmedi veya dağıtılmadı. **Açık:** gerçek Windows11 RX9070XT, NeuralHub modeliyle OptiScaler/Streamline factory→ilk doğal Present→compute-ready→Evaluate→fiziksel gösterilmiş ara kare; ayrıca gerçek oyun FPS/latency/ghosting ve tam kurucu kabulü. Yeni ürün ZIP/PE veya release yok.
