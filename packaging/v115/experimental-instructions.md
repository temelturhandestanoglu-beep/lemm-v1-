## Deneysel ayarlar ve test sırası (her ayar Insert menüsünden; INI düzenlemek gerekmez)

Bütün yeni ayarlar varsayılan kapalıdır; kapalıyken 1.1.4 ile aynı davranır. 1.1.4'ün ayarları aynen geçerlidir.
Her ayar için: önce kapalıyken 60 saniyelik ölçüm, sonra açıkken aynı sahnede 60 saniyelik ölçüm.
Ölçüm: Insert → MFG telemetri ve gecikme → "60 saniyelik ölçüm başlat". Dosya: OptiScaler.log yanında Lemmylevni-Olcum-*.txt.
Ölçüm dosyasının son satırı ("Deneysel: ...") hangi ayarların açık olduğunu gösterir.
Her testte "FPS katmanında Lemmylevni durum satırı" açık olsun. Çevrimiçi ve hile korumalı modlarda deneme.

| Ayar | Menüde yeri | Varsayılan | Ne zaman dene | Neye bak |
|---|---|---|---|---|
| F5 güven eşikleri | NR → Motion engine = F5 | %15 / %10 | F5 + MFG takılıyorsa | reddetme %25, geri dönme %15; durum satırında "MFG uygun: hayır" azalmalı |
| F5 çok reddederse FidelityFX'e geç | NR → Motion engine = F5 | kapalı | eşik değişikliği yetmezse | log'da F5-AUTO-FFX; durum satırında "Hareket: Legacy" |
| OpenGL XeFG giriş beklemesi | MFG telemetri ve gecikme | 0 ms (kapalı) | yalnız OpenGL oyun + XeFG | 8 ms; ölçümde "yetişmedi" sayısı |

60 saniyelik ölçüm artık varsayılan menü modunda da biter (1.1.4'te bitmiyordu).
