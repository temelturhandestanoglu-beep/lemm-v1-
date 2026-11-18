# S9 F5 CameraFusion ve aynı kaynakta kurulumun korunması

> **For agentic workers:** Use superpowers:executing-plans to implement this already-authorized continuation. Steps use checkboxes.

**Goal:** Kayıtlı S9 adayındaki aynı piksel/çağrı içindeki kesin hareket maliyeti tekrarını yeniden üretmek, kaynak davranışını koruyarak gerçek SM5 shader'a aktarmak; ayrıca yeniden üretilen aynı-kaynak guide boşluklarında gereksiz F5 kurulumunu gidermek ve yeniden kurulabilir bir kaynak checkpoint'i teslim etmek.

**Architecture:** S8 commit'i `f93055839fc7ff06f3c968c3666ab97663cdf588` korunur. CameraFuse yalnız aynı çağrıda aynı p/w/cur ve bit-eşit sonlu hareket için önceki maliyeti kullanır. Çalışan runtime gömülü Smooth DXBC kullandığından kaynak, SM5 bytecode ve manifest birlikte güncellenir.

**Tech Stack:** HLSL cs_5_0, Microsoft D3DCompile O3, C++20 CPU davranış fixture'ları, Python doğrulama ve Git bundle.

**Spec:** https://app.notion.com/p/41ace7dda3a8817db1c7d5dc3291645d ve https://app.notion.com/p/41ace7dda3a8816a94c7f7cb34580481 — S9 ara aday / FLOW-01. Kaynak aday ZIP SHA256 `3831ee7a75e9a030b75e76607725752aefef9685c89caa1c435fa0ac37435508`.

## Global Constraints

- Hat D6 + S1–S8; kayıp özgün 1.6.5 R1 değildir. S1–S8 tekrar yazılmaz.
- AMD XeMFG, ANR, Streamline girdisi, NR, model/SDK/kalite/çarpan/varsayılanlar korunur.
- Kaynaklar kullanıcıdan yeniden istenmez. Yeni arşive font/model eklenmez.
- Aynı pikselde değişmeyen pencere içindeki kesin hesap tekrarını azaltmak, oyun takılmasının kök nedenini kanıtlamak değildir.
- FLOW-01 yalnız aynı oyun sahnesindeki taban–aday–taban F5/bekleme/reset/kaynak kare süresi ölçümleriyle kapanır. Bu ortamın CPU/derleme kanıtı bunun yerine yazılmaz.
- Varsayımsal beklemeler kaldırılmaz; GPU/COM kaynak ömrü değiştirilmez.

## Review Focus

- Kesirli dikey/diyagonal hareket ve clamp: CPU fixture iki eksende doğrusal filtrelemeli; hedefli örnek kontrolü ve diferansiyel vakalar.
- Eşit anahtarın farklı piksel/kare/pencereye taşınması: değişen p/w/cur ve previous texture ile ardışık çağrı testleri.
- Karışım sonrası değişmiş motion ile eski maliyetin eşleştirilmesi: orijinal anahtarı koruyan test ve kasıtlı bozulma.
- Sonlu olmayan, bir ULP farklı ve işaretli sıfır anahtarlar: gerçek equality helper davranışını doğrudan sınama; geçersiz koordinatları sampler'a göndermeme.
- Gömülü shader'ın eski kalması ve diğer shader'ların değişmesi: source closure/SM5/bytecode kontrolleri ve aynı derleyiciyle --check.

## Task 1 — Adayın gerçek üretim davranışını yeniden üret

**Files:** `tests/test_f5_photo_cost_s9.py`, `tests/fixtures/camera_fuse_s8.hlsl`, `tests/test_smooth_region163.py`, `tests/smooth_region163_fixture.cpp.in`, `OptiScaler/legacy_motion/motion/CameraFusion_Hlsl.h`.

**Interfaces:** CameraFuse(int2 p, float2 motion, float structure, float vectorEvidence, bool cached, float2 regional, float conflict, float coherence, inout float support) unchanged; helper CameraSameMotion(float2, float2) is invocation-local equality only.

- [x] Verify clean S8 baseline with actual `.github/workflows/birim-testleri.yml` command steps in a separate worktree.
- [x] Restore candidate tests before production changes; verify exact frozen functions match S8 and reproduce redundant-cost failures on S8.
- [x] Strengthen sampler/test coverage above without changing production expectations; preserve red logs.
- [x] Apply the recovered narrow CameraFusion candidate, then run the extended differential suite and 18 SmoothRegion scenarios.
- [x] Verify four realistic wrong-key/epsilon/inactive-region/wrong-cost mutations fail behaviorally after compiling; cover pixel/frame isolation with changing inputs.

Expected: unchanged output bits on the modeled float32 cases, no extra CameraPhotoCost calls, strictly reduced calls for exact repeated candidates. These are operation counts, not measured GPU time.

## Task 2 — Derlenmiş üretim shader'ını tamamla

**Files:** `OptiScaler/legacy_motion/native/F5LowShaderBytecode.h`, `OptiScaler/legacy_motion/native/F5SmoothShader.json`, `.github/workflows/birim-testleri.yml`.

**Interfaces:** existing `tools/build-f5-sm5-compiler.py` and `tools/build-f5-smooth-shader.py`; existing runtime Find("Smooth").

- [x] Recreate the pinned Microsoft SM5 toolchain and compile unchanged S8 to compare embedded bytes.
- [x] Observe source/bytecode verifier reject changed HLSL with old embedded bytecode.
- [x] Generate only Smooth DXBC and manifest with original cs_5_0/O3 settings; compare all unrelated embedded arrays.
- [x] Recompile with --check, run bytecode integrity tests, and record compiler statistics without inferring real GPU performance.
- [ ] Add S9 behavioral/Smooth/source validation gates to the current local workflow; run the full workflow and relevant F5/ANR/XeFG regressions once on frozen final sources.

## Task 3 — Aynı kaynakta geçici boşluk sonrası F5 kurulumunu koru

**Files:** `OptiScaler/dlssnr/amd/PresentExperimental.h`, `tests/test_f5_history_reuse_s9.py`, `tests/f5_history_reuse_s9_fixture.cpp.in`; mevcut fixture imza uyarlamaları ve workflow.

**Interfaces:** `ResetGuideHistory(bool retainF5 = false)` yalnız tamamlanmış sahip fence'inden sonra, aynı geçerli kaynak identity/generation için hazır ve başarısız olmayan F5 nesnesini koruyabilir. `FollowGuideSource` bu dar koşulu seçer. Boyut/kaynak değişimi, geçersiz kimlik, gönderilmemiş kayıt ve başarısız kurulum eski tam-yıkım yolunu korur.

- [x] Gerçek Context/F5 Init/Reset gövdeleriyle, aynı kaynakta beş boşluktan sonra 6 derleme/PSO kurulumunu yeniden üret.
- [x] Aynı fixture'ın yeni kabul beklentilerini değiştirilmemiş S8'de çalıştır: 13 kontrol geçer, 3 gereksiz yeniden-kurulum vakası başarısız olur.
- [x] Dar değişikliği doğrula: 16 senaryo; beş boşlukta kurulum 1, warmup 6; source/size/failure ve fence korumaları.
- [x] Derlenen kasıtlı yanlış kaynak varyantlarını davranış assertion'larıyla reddet.
- [x] Mevcut Present guide ve source continuity testlerini beklentilerini gevşetmeden çalıştır.

### İnceleme sonrası S9c: gönderilmemiş kaydın korunmasını engelle

- [x] Gerçek SubmitOwnLists normal no-list reddini ve kayıt/gerçek kaynak durumu ayrışmasını testte yeniden üret; eski 16 senaryoyu koru.
- [x] Aynı 23 vakayı eski S9b'de çalıştır: 20 kontrol geçer, üç yeni kabul vakası başarısız olur; izole HasUnsubmittedRecording adayı 23/23 geçer.
- [x] `pending_ && !submitted_` kaydı olan F5 nesnesini koruma; iki liste çalışmış enqueue reddi ve yarım/signal-hatalı gönderim denetimlerini koru. Son ana çalışma ağacında 23/23 ve mevcut guide safety'yi yeniden çalıştır.
- [ ] Bağımsız inceleyiciye düzeltmeyi yeniden göster; son sabit kimlikte 45 grup ve altı Windows çapraz-derleme hedefini doğrula.

Queue-busy simülasyonu opt-in sıfır bütçe kullanır; varsayılan bütçe 4000 ms olarak kalır. Bridge-bypass ayrı bir üretim yoludur. Bu test oyun içi sıklığı veya GPU gecikmesini ölçmez.

## Task 4 — İnceleme, kimlik ve geri kurma

**Files:** `docs/stabilization/progress.md`, this plan, cumulative source/evidence bundle outside the repo.

- [ ] Obtain independent source/test review and resolve material findings with failing-then-passing tests.
- [ ] Commit source/tests/shader/records under a distinct S9 identity; verify clean tree and diff scope.
- [ ] Save cumulative D6–S9 source bundle/patch/changed files/evidence; read it back and restore the identical commit/tree in a clean repository using the documented D1/D6 bases.
- [ ] Update existing Notion guide/log/archive with exact IDs and bounded claims. Explicitly retain unresolved FLOW-01 and real Windows/GPU acceptance.

## Execution decisions

- Existing user authorization covers continuing and tests/simulations; no repeated design/permission prompt.
- This fresh restored checkout is isolated from the user's game installation and default remote branch. A separate detached baseline worktree prevents in-flight tests from reading changing source.
- Broad runtime changes require a new reproducible defect; the parallel audit alone does not authorize speculative synchronization removal.
