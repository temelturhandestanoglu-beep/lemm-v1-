# GL-X64-01 · 64 bit OpenGL menüsü başlatılamadığında çökme

**P0 etkisi, destek dışı sürücü, N dışında.** Windows Server 2022'nin Microsoft GDI Generic 1.1.0 uygulamasında normal açılan program, x64 DLL ve varsayılan menüyle `C0000005` çıkış kodu veriyor. İki sürümde de aynı. GDI Generic 1.1 kullanılıyorsa x64 OpenGL bağlantısını etkinleştirmeyin. Bu sınamanın menü kapalı kontrolü herhangi bir ürün yaması veya desteklenen kullanım önerisi sayılmadı.

## Tekrar ve kapsam

[İlk test](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52570332371/job/162660433824) Windows'ta [gl_window_smoke.cpp](../../../tests/gl_window_smoke.cpp) ile NR ve FG kapalıyken çalıştı. Her kip ayrı süreç. Uygulama yerel modülü işletim sisteminin modülünden ayırt ediyor. [INSTALL-DLSSNR](../../../INSTALL-DLSSNR.md#L244-L263) deneyselleştirilen x64 yolu tarif ediyor. Deneme dizininde paketteki `OptiScaler.dll` dosyası `opengl32.dll` adıyla kullanıldı. x64 KUR.bat listesinde bu ad yok.

| Test | Modsuz | Dağıtılan 2.1.22 |
|---|---:|---:|
| x64 pencereyi yeniden oluşturma, 150 boyut, farklı ve aynı boyutta iki pencere | 4/4 geçti | 4/4 erişim ihlali |
| [x86 kurulu vekil](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52570332371/job/162660434169) aynı dört durum | 4/4 geçti | 4/4 geçti. Boyut sınamasında 203 → 203 tanıtıcı |

[İkinci düzenek](../../../.github/workflows/gl-ayir222.yml) her özgün ZIP'in SHA-256 özetini doğrular. [Gözlemci](../../../tests/installed222/gl_ayir222.cpp) bağlam oluşturulduktan sonra sürümü okur, ilk üç SwapBuffers dönüşünü kaydeder. Oyundaki sağlayıcıyı taklit etmez. Denenen x64 sürücünün `glCreateShader` girişi yok. DLL yanında özgün çalışma zamanı ve model dizini ile yeni kopyalarda `recreate` komutu üçer defa çalıştırıldı. Hata kodu yalnızca ilk şans istisnasına dayanmaz.

| Sürüm | Windows modülü | Ürün ve OverlayMenu=false | Ürün ve OverlayMenu=auto |
|---|---:|---:|---:|
| [2.1.21](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52570738267/job/162661845949) | 3/3 çıkış 0 | 3/3 çıkış 0 | 3/3 C0000005 |
| [2.1.22](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52570738267/job/162661846303) | 3/3 çıkış 0 | 3/3 çıkış 0 | 3/3 C0000005 |

## Neden ve karar

Beklenen, yetersiz bağlamda çizici başlatılamadığında uygulamanın sunuma devam edebilmesi. [GL_Hooks.cpp 179–209](../../../OptiScaler/hooks/GL_Hooks.cpp#L179-L209) → [NeedsContext ve Setup](../../../OptiScaler/menu/menu_overlay_gl.cpp#L21-L64) → [ImGui yükleyicisi](../../../OptiScaler/include/imgui/imgui_impl_opengl3.cpp#L293-L315). İlk giriş işlev tablosunu dolduruyor. [Sürüm denetimi](../../../OptiScaler/include/imgui/imgui_impl_opengl3_loader.h#L802-L834) 2.0 altını açıkça reddediyor. Başarısız girişten sonra `glGetIntegerv` dolu kaldığından ikinci çağrı denetimi atlayabiliyor. Aynı 1.1.0 bağlamının günlüğünde sırayla `renderer failed` ve `renderer ready` var. İlk üç sunum dönüyor. Sonra sıfır adresinde erişim ihlali ve süreç kaybı var. Kesin son çağrı için simgeli yığın dökümü yok.

İş emri desteklenmeyen bileşimleri dışlıyor. Buradaki ayrım x64 menü yükleyicisinin doğrudan reddettiği **1.1.0 bağlamı**. Bütün OpenGL uygulamalarına veya fiziksel GPU'ya genellenemez. Kullanılabilir GLSL ve gerekli girişleri olan destekli sürücüde tekrar henüz yok. Böyle bir ortamda görülürse kritik hata olarak yeniden değerlendirilmeli. Öneri, başarısız yükleme sonucunu aynı nesilde koruyup uygun yeni bağlamda yeniden sınamak. Bu denetimde ürün değiştirilmedi.
