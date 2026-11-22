# Lemmylevni 2.2.0 candidate.2 teslim doğrulaması

**Sonuç:** Son kaynak, derlemeler, CPU kayıtları, mühürlü paket, üç kurulum matrisi ve çevrimdışı kaynak geri yüklemesi doğrulandı.

- Kaynak commit’i `147dd9101bccd6fd0db750daa4756446e915b0e2`, Git ağacı `4dc9af38012d2b80c1ab144510f014e6ad6fcfd8`. Temiz çalışma ağacında 8653 izlenen dosya.
- Kaynak manifesti SHA-256 `1017044f0807163abaa0a2084fa62611167937f153e53f5338c3d3f987482637`. Arşiv SHA-256 `d3fc6726b31fce93ed1150b7b7a96de04cc5c7cce15d11de91027e04b015258e`.
- Arşivin 8659 kaydı, belge ve kaynak baytları, Git bundle kimliği ve 123 erişilebilir commit doğrulandı.
- Tam CPU iş akışında 21/21 adım başarılı. Çalıştırılmış betik ve günlük özetleri paketteki kanıtlarla eşleşti.
- Mühürlü pakette 2188 dosya, 1180 çalışma zamanı hedefi ve pinli 32 ANR B20 dosyası/bildirimi doğrulandı.

| Rol | Mimari | PE türü | SHA-256 |
|---|---|---|---|
| core | x64 | DLL | `6866ef6c854df8cf77c2e2b76e45250b233f18513d0d19e8664e4b44526da064` |
| nr-runtime | x64 | DLL | `0d66d26bd56c4626170418dfb2a43647f5b280a602ffcba6f080566bffdd3f34` |
| host | x64 | EXE | `0f36e7b558e5d70d90f88e216b5f5f7e399c9ac2ef45bbd47e774aa5215cbbb7` |
| dxgi | x86 | DLL | `66cc4742725386a57372d965717bdc17272c0dcfd631af7ae48a70ecf64c80c8` |
| d3d9 | x86 | DLL | `988c669e516060875936a37c24f4067d70bebb24bbcbd3b6ee201fe83fbc2ad8` |
| opengl32 | x86 | DLL | `9b44c98b081f42693f605e3f01eeaff931959fbb8043412a387c0ee60355a192` |

Mochizuki’nin yedi mevcut dışa aktarımı aynı ordinal değerlerini koruyor. Tek ek dışa aktarım `MochizukiNrReleaseIdle@8`. Özgün GLSL kaynağı erişilemeyen `stage_stats` ve `seq_scrub` tanı shader’ları için korunmuş SPIR-V başlıkları ve özetleri doğrulandı.

| Yükseltme tabanı | Geçen uygulanabilir senaryo | Aynı bayt, uygulanamaz | PowerShell işlemi | Beklenen ret |
|---|---:|---:|---:|---:|
| 1.6.4 | 30 | 4 | 82 | 22 |
| 2.1.0 | 30 | 4 | 82 | 22 |
| 2.2.0 | 30 | 4 | 82 | 22 |

Kurulum işlemleri çalıştırılmayan sentetik oyun EXE’leriyle gerçek paket dosyaları üzerinde yapıldı. Geri alma ve kaldırma kayıtları kullanıcı ayarlarını, model verilerini ve örnek Daniel dosyalarını kapsıyor. Gerçek Windows oyunu, fiziksel GPU, özel Daniel hostu, VRAM/FPS ve görüntü kalitesi bu çalışmada ölçülmedi. Sürüm aday statüsünde.
