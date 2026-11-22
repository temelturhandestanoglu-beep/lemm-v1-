# Lemmylevni 2.2.0 candidate.3 teslim doğrulaması

**Sonuç:** Son kaynak, derlemeler, CPU kayıtları, mühürlü paket, candidate.2 → candidate.3 kurulum matrisi ve çevrimdışı kaynak geri yüklemesi doğrulandı.

- Kaynak commit’i `7b63c219e046db6ba07d78cfc6395f727526dff4`, Git ağacı `8eb9e893bdf0369efb15f8cfcdcd17d24ae9121e`. Temiz çalışma ağacında 8664 izlenen dosya.
- Kaynak manifesti SHA-256 `6485f2b3b3727e6a653aba17a5a381358e03155d95e4fdf72e6254f783c7a383`. Arşiv SHA-256 `c6942ff41d3325c487ddabac08a224024382d23e141553d8072f4044565412d2`.
- Arşivin 8670 kaydı, belge ve kaynak baytları, Git bundle kimliği ve 131 erişilebilir commit doğrulandı.
- Tam CPU iş akışında 24/24 adım başarılı. Çalıştırılmış betik ve günlük özetleri paketteki kanıtlarla eşleşti.
- Mühürlü pakette 2194 dosya, 1180 çalışma zamanı hedefi ve pinli 32 ANR B20 dosyası/bildirimi doğrulandı.

| Rol | Mimari | PE türü | SHA-256 |
|---|---|---|---|
| core | x64 | DLL | `8c134cc97ac07542776a8996d30298e0f47dab9acd5cae4b8db310bc988eac30` |
| nr-runtime | x64 | DLL | `10ba984a1327800db2540160d734da7f6fc21d235b1d6859a285c3552ba3610e` |
| host | x64 | EXE | `0f36e7b558e5d70d90f88e216b5f5f7e399c9ac2ef45bbd47e774aa5215cbbb7` |
| dxgi | x86 | DLL | `66cc4742725386a57372d965717bdc17272c0dcfd631af7ae48a70ecf64c80c8` |
| d3d9 | x86 | DLL | `988c669e516060875936a37c24f4067d70bebb24bbcbd3b6ee201fe83fbc2ad8` |
| opengl32 | x86 | DLL | `9b44c98b081f42693f605e3f01eeaff931959fbb8043412a387c0ee60355a192` |

Mochizuki’nin yedi mevcut dışa aktarımı aynı ordinal değerlerini koruyor. Tek ek dışa aktarım `MochizukiNrReleaseIdle@8`. Özgün GLSL kaynağı erişilemeyen `stage_stats` ve `seq_scrub` tanı shader’ları için korunmuş SPIR-V başlıkları ve özetleri doğrulandı.

| Yükseltme tabanı | Geçen uygulanabilir senaryo | Aynı bayt, uygulanamaz | PowerShell işlemi | Beklenen ret |
|---|---:|---:|---:|---:|
| 2.2.0 | 30 | 4 | 82 | 22 |

Kurulum işlemleri çalıştırılmayan sentetik oyun EXE’leriyle gerçek paket dosyaları üzerinde yapıldı. Geri alma ve kaldırma kayıtları kullanıcı ayarlarını, model verilerini ve örnek Daniel dosyalarını kapsıyor. Gerçek Windows oyunu, fiziksel GPU, özel Daniel hostu, VRAM/FPS ve görüntü kalitesi bu çalışmada ölçülmedi. Sürüm aday statüsünde.
