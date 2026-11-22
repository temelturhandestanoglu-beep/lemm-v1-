# Lemmylevni 2.2.0 candidate.4 teslim doğrulaması

**Sonuç:** Son kaynak, derlemeler, CPU kayıtları, mühürlü paket, candidate.3 → candidate.4 kurulum matrisi ve çevrimdışı kaynak geri yüklemesi doğrulandı.

- Kaynak commit’i `ed158614d479f67b24c8f9bcde73ad9cef3f46fd`, Git ağacı `d454aec155ef1e200e99d6bb75afc8e90ce25bb0`. Temiz çalışma ağacında 8675 izlenen dosya.
- Kaynak manifesti SHA-256 `b3193f81318bb99620ed6e893ff52808445c22f7931135b4ecdb52947a47ef9c`. Arşiv SHA-256 `edf6544b200ceb280e19e35502a6a78798743d10b31f87d47115caa0f2d54cce`.
- Arşivin 8681 kaydı, belge ve kaynak baytları, Git bundle kimliği ve 145 erişilebilir commit doğrulandı.
- Tam CPU iş akışında 27/27 adım başarılı. Çalıştırılmış betik ve günlük özetleri paketteki kanıtlarla eşleşti.
- Mühürlü pakette 2200 dosya, 1180 çalışma zamanı hedefi ve pinli 32 ANR B20 dosyası/bildirimi doğrulandı.

| Rol | Mimari | PE türü | SHA-256 |
|---|---|---|---|
| core | x64 | DLL | `6737f9556246470b8539574b267afafcb4253fd267a32bfb42d0d2d7884a048c` |
| nr-runtime | x64 | DLL | `be3a320f38cc03afe4c02eaa11d303e71234144f76dd6b871e22e079a26eef4e` |
| host | x64 | EXE | `0f36e7b558e5d70d90f88e216b5f5f7e399c9ac2ef45bbd47e774aa5215cbbb7` |
| dxgi | x86 | DLL | `66cc4742725386a57372d965717bdc17272c0dcfd631af7ae48a70ecf64c80c8` |
| d3d9 | x86 | DLL | `988c669e516060875936a37c24f4067d70bebb24bbcbd3b6ee201fe83fbc2ad8` |
| opengl32 | x86 | DLL | `9b44c98b081f42693f605e3f01eeaff931959fbb8043412a387c0ee60355a192` |

Mochizuki’nin yedi mevcut dışa aktarımı aynı ordinal değerlerini koruyor. Tek ek dışa aktarım `MochizukiNrReleaseIdle@8`. Özgün GLSL kaynağı erişilemeyen `stage_stats` ve `seq_scrub` tanı shader’ları için korunmuş SPIR-V başlıkları ve özetleri doğrulandı.

| Yükseltme tabanı | Geçen uygulanabilir senaryo | Aynı bayt, uygulanamaz | PowerShell işlemi | Beklenen ret |
|---|---:|---:|---:|---:|
| 2.2.0 | 30 | 4 | 82 | 22 |

Kurulum işlemleri çalıştırılmayan sentetik oyun EXE’leriyle gerçek paket dosyaları üzerinde yapıldı. Geri alma ve kaldırma kayıtları kullanıcı ayarlarını, model verilerini ve örnek Daniel dosyalarını kapsıyor. Gerçek Windows oyunu, fiziksel GPU, özel Daniel hostu, VRAM/FPS ve görüntü kalitesi bu çalışmada ölçülmedi. Sürüm aday statüsünde.
