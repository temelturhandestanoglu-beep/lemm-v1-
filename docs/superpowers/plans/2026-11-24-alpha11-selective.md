# Alpha11 seçilmiş düzeltmeleri uygulama planı

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development or superpowers:executing-plans.

**Goal:** 2.3.6'ya iki doğrulanmış Alpha11 kararlılık düzeltmesi eklemek.
**Architecture:** COM sahipliği ve Vulkan görüntü listesi ayrı dosyalarda bağımsızdır.
**Tech Stack:** C++20/23, COM, Vulkan, Python, Clang Windows cross-build.
**Spec:** docs/superpowers/specs/2026-11-24-alpha11-selective-design.md

## Global Constraints

Taban95356098; kalite/NR/F5 aynı; test/log görevi ve yeni kullanıcı release'i yok.

## Review Focus

Native son referansı koru; same-object/QI dengesini koru; ödünç girdiyi bırakma;
Vulkan küçük dizi/VK_INCOMPLETE/sentinel ve sorgu hataları/native rota aynı kalsın.

### Task 1: FG Streamline proxy sahipliği

**Files:** OptiScaler/framegen/IFGFeature.h, IFGFeature_Dx12.cpp,
dlssg/DLSSG_Dx12.cpp, ffx/FSRFG_Dx12.cpp, xefg/XeFG_Dx12.cpp;
tests/test_fg_owned_proxy236.py, tests/fg_owned_proxy236.cpp.in.
**Interface:** ReplaceWithRealObject(std::string, T*&); borrowed probe aynı.

- [ ] Gerçek probe/16 oluşturma noktasıyla eski kusuru gösteren test yaz/çalıştır.
- [ ] Native AddRef → proxy Release → assignment helper'ını uygula.
- [ ] Pozitif/negatif/tekrar oluşturma kontrollerini geçir; dar commit oluştur.

### Task 2: Vulkan FG görüntü listesi kapasitesi

**Files:** OptiScaler/hooks/Vulkan_Hooks.cpp; tests/test_vk_fg_images236.py;
tests/vk_fg_images236.cpp.in.
**Interface:** hkvkGetSwapchainImagesKHR; FG-owned dış çağrıda query-before-fill.

- [ ] Gerçek hook gövdesiyle eski fazla kapasite kusurunu yeniden üret.
- [ ] Upstream eead1e7 bloğunu uygula; query/hata/native/sentinel testlerini geçir.
- [ ] Yalnız bu görev dosyalarını commit et.

### Task 3: Birleşik doğrulama ve kayıt

**Files:** .github/workflows/birim-testleri.yml;
docs/releases/2.3.6/ALPHA11-SECILEN-DUZELTMELER.md.

- [ ] Yeni testleri workflow'a ekle; temiz commit'ten workflow ve Windows
      hedefli çekirdek derlemesini bir kez çalıştır.
- [ ] Bağımsız inceleme, kanıt/sınır raporu ve özel checkpoint patch/bundle.
