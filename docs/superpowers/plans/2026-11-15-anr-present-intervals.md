# ANR sunum ölçümü çakışma düzeltmesi Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox syntax for tracking.

**Goal:** Gerçek SDK Present çağrısı ile sayaç sorgusu arasına başka bir Present girdiğinde aynı son kare grubunun iki kez sayılmasını engellemek.

**Architecture:** Sayaç, gerçek Present başlamadan önce bir kapsam bileti açar. Kapsamlar çakışırsa ölçüm penceresi ve bütün eski biletler geçersizleşir; SDK çağrısını, FG kilidini, fence beklemelerini veya kare üretimini değiştirmeden FPS bilinmiyor olur. Başarılı ve tek başına ilerleyen sonraki kapsamlar yeni bir başlangıç kurar.

**Tech Stack:** C++20, mevcut PresentedRate mutex/epoch sözleşmesi, üretimden çıkarılmış C++ testleri, ASan/UBSan, Microsoft SM5 derleyicisi, Clang Windows cross-build ve PowerShell kurulum doğrulaması.

**Spec:** Kullanıcının ikinci test turu isteği; teslim kanıt arşivindeki `round2/anr/late-query-red/results.json` tekrarlanabilir hata kanıtı. Aynı gruptaki iki SDK sorgusunun çakışmaması yeterli değildir; gerçek Present ve sonrasındaki sorgu birlikte kapsanmalıdır.

## Global Constraints

- Teslim edilmiş başlangıç kaynağı: `54cab51088e735cc211c3873536e17bfcd152575`.
- İlk tur arşivleri ve günlükleri değiştirilmeyecek; düzeltilmiş 1.6.3 derlemesi ayrı kaynak commit'i ve R2 teslim kimliği taşıyacak.
- FGMutex, SDK pacing, GPU fence, interpolation, Reflex ve F5 shader davranışına sayaç hatası gerekçesiyle müdahale edilmeyecek.
- Gerçek Windows/GPU/oyun FPS ölçümü yapılmış gibi raporlanmayacak.
- Bütün gerçek başarısız denemeler korunacak; kurulum/araç yolu hataları üretim hatası olarak veya geçmiş test olarak sayılmayacak.

## Review Focus

- A Present döner, B Present ve sorgu tamamlanır, A geç sorgular: iki biletin de FPS üretmemesi.
- A açıkken B biter, C başlar: eski A ve C'nin yeni pencere açamaması.
- SDK sorgusu sürerken reset veya başka Present başlar: sorgu dönüşünün epoch kontrolünü geçememesi.
- Başarısız Present, erken dönüş ve kapsam imhası: aktif kapsam sayısının tam bir kez azaltılması ve sonraki sağlıklı ölçümün toparlanması.
- Normal tek iş parçacıklı akış, SDK hata backoff'u ve yeniden giren logger: doğru sayımın ve mevcut sınırlı log sıklığının korunması.

## Task 1: Sayaç kapsamı ve RED/GREEN

**Files:** `OptiScaler/framegen/dlssg/PresentedRate.h`, `DLSSG_Common.h`, `DLSSG_Common.cpp`, `OptiScaler/hooks/FG_Hooks.cpp`, `tests/test_dlssg_present_packets.py` veya aynı gate'e bağlı ayrı test.

- [x] İki gerçek üretim gözlem gövdesiyle, son SDK grubunun iki kez sayıldığı deterministik RED oluştur.
- [x] RED'i kök yürütücüde yeniden çalıştır; 2+3 yerine 3+3/200ms hesabı ve çıkış1 doğrulansın.
- [x] Begin/End kapsamını kısa sayaç kilidi, epoch ve tam bir kez RAII temizliğiyle uygula; SDK çağrısı boyunca kilit tutma.
- [x] Yukarıdaki beş review koşulu için gerçek üretim koduyla GREEN ve bozma kontrollerini çalıştır.
- [ ] Bağımsız incelemeden sonra üretim patch'ini uygula; bütün kaynak değişikliklerini temiz bir commit'e sabitle.

## Task 2: Yeni derleme ve teslim doğrulaması

- [ ] Yeni interval testi eklenmiş standart koşucuyu yeni commit'te bütün 222 giriş noktası ve doğrulanmış 1.5.6 helper referansıyla çalıştır; yeni test gate'i de zorunlu olsun.
- [ ] Aynı commit'ten beş Windows bileşenini yeniden derle; çekirdekte gerçek Microsoft SM5 bytecode eşitliğini ve menü sürümünü kontrol et.
- [ ] Tam paketi mevcut sıkı v163 builder ile oluştur; tüm dosya hash ve sürüm/commit zincirini doğrula.
- [ ] Gerçek PowerShell yeni kurulum/yükseltme/geri alma/kaldırma matrisini çalıştır; önceki 1.6.3'ten düzeltilmiş 1.6.3'e geçişi ayrıca doğrula.
- [ ] Yeni rapora shader, toparlanma, eşzamanlı ANR ve tam regresyon kanıtlarını bağla; ölçülmemiş fiziksel FPS sonucunu açık bırak.
