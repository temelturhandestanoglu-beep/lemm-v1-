# Lemmylevni 2.1.19 · Doğrulama kaydı

[Tam kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.19/Lemmylevni-2.1.19-Tam-Kurulum.zip) · [Sürüm notları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.19) · [Kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.19) · [Değişiklikler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/lemmylevni-2.1.18...lemmylevni-2.1.19)

- Kaynak ve etiket [`08e6440e1a0250d5216ef05683cd36f4d92cb896`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/08e6440e1a0250d5216ef05683cd36f4d92cb896)
- ZIP boyutu 425.732.672 bayt, SHA-256 `1cece6cf5deb8fc5e1234eb1130c853fb0b003cee8d1304c8c76f364191cffda`
- İç dosya listesi SHA-256 `6ee705530ad4b6992cabfdba641b27af82dd43bdd662f6f95c835cff3c94290d`
- [CI 51842246547](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51842246547) · [Tam paket işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51842246547/job/160289422596) · [Yayın 51850975285](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51850975285)
- Doğrulanan test çıktısı [17873061821](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51842246547/artifacts/17873061821) ve yayımlanan ZIP aynı boyut ve SHA-256 değerine sahiptir. Geçici Actions çıktısı süreli, kalıcı indirme bağlantısı yukarıdadır.

## Neler sınandı?

[Windows, CPU ve yazılımsal grafik testlerinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51842246547) 15 iş geçti. Kontroller bilerek bozulan 38 paketin tamamını reddetti. Yayın öncesi yeniden oluşturulan kurulum dosyalarıyla indirilen paketin içeriği eşleşti.

| Alan | Sonuç |
|---|---|
| Kurulum | x86 ve x64 temiz kurulum, 2.1.18’den güncelleme ve tekrarlanan güncelleme. Her birinde NR altında 2.324 dosya. |
| ZIP | 2.003 giriş, iç listedeki 2.002 dosya doğrulandı. Önceki pakete göre 1.568 aynı, 161 değişen, 274 yeni, 11 kaldırılan dosya. [İzin verilen farklar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/08e6440e1a0250d5216ef05683cd36f4d92cb896/tests/lemmylevni2/delta219.tsv) |
| Mochizuki | v0.1.2-alpha, `561258f55ab1e220933597a01c2b7dd179d35269`. Small 52/52, Silver 70/70, 88 ayrı ACO kaydı ve 232 dosya özeti. [Aktarım gerekçeleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/08e6440e1a0250d5216ef05683cd36f4d92cb896/third_party/mochizuki/UPSTREAM.md) |
| Yerel kontroller | 36/36 kaynak ve birim testi, 142/142 korunan dosya, 320 ayar birleşimi, 400 temsili ağ değişimi. Altı görüntü programı yeniden derlendi. Dördü 2.1.18 ile birebir aynı, ikisi onaylanmış siyah düzeyi düzeltmeleri. |
| İz azaltma | Deneme çıkarıldı. Perde ve gece sahnelerinde iz artmıştı. [İki güçte sahne ölçümleri ve bitirilmeyen denemeler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/08e6440e1a0250d5216ef05683cd36f4d92cb896/evidence/2.1.19/hayalet/SONUC.md) |
| Açılış | Sistem, hata ayıklama katmanı ve 32 bit köprü denetimleri geçti. |

## Mochizuki’den alınanlar

| Değişiklik | Karar ve gerekçe |
|---|---|
| Yeni Small ve Silver FP8 programları, ACO eşlemeleri ve ağırlık farkları | RX 9000 için alındı. İlk kullanımda kurulu modelden hazırlanır. |
| Yeni hesap planları, dolgu ve sabit tablolar | Yalnız yeni ağların gerektirdiği kısımlar alındı. Standart Small ve Silver planları korundu. |
| Standart ağlar, RDNA2 ve RDNA3 işlemleri | Mevcut dosyalar korundu. Yeni hızlandırma RX 9000 içindir. |
| Başka yükleyiciler, ReShade, Linux’a özgü çalışma zamanı ve D3D12 Direct | Bu paketin Vulkan ve Windows kurulum yolu bunları kullanmıyor. |
| Üst kaynağın RenoDX düzenlemesi | Yerel görüntü programlarının doğrulanmış çıktılarını korumak için alınmadı. |

[470 kaynak yolunun dökümü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/08e6440e1a0250d5216ef05683cd36f4d92cb896/evidence/2.1.19/mochi/kaynak.tsv)

## Görüntü ve açık bulgular

[Standart ağların 640×384 ölçümünde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/08e6440e1a0250d5216ef05683cd36f4d92cb896/evidence/2.1.19/mochi/SONUC.md) her ağ kendi Gerçek 2 çıktısıyla karşılaştırıldı. İkame görüntüler ve yazılımsal Vulkan kullanıldı. Sade 3,00’te standart Silver üç sınırı geçti. Standart Small’da kask arkasındaki ton farkı derinliksiz 2,039 ve derinlikli 1,895 kod ile 1,351 sınırını aştı. Sade bu sonuçlara göre değiştirilmedi.

Yeni hızlı ağların görüntüsü, titremesi, ince ayrıntısı ve rengi Sade ile ölçülemedi. Yazılım sürücüsü gerekli FP8 ve Vulkan ikili program desteğine sahip değildi. Oyun içinde performans artışı veya izlerin tamamen giderildiği doğrulanmadı. Önceki paketlerin oyun günlükleri bu sürümün sonucu sayılmaz.

## Oyunda kontrol edilecekler

1. Cronos’ta aynı yerde standart ağ ve aynı ailenin OPTIMIZED ağıyla NR süresi, FPS ve görüntüyü karşılaştırın.
2. Sade 2,00 ve 3,00’te aynı ağın Gerçek 2 görüntüsünü referans alıp karakterin arkasındaki düz duvara, ince dokuya, renge ve titremeye bakın.
3. World at War veya Call of Duty 2’de siyah düzeyinin Otomatik konumunda koyu kol ve kumaştaki basamakları inceleyin.
4. 32 bit oyunda isteğe bağlı gecikme ayarını açıp kapatın. Fare tepkisini ve özellikle yükleme sonrası kare akışını karşılaştırın.
5. Açık ve koyu alanlar arasında geçişte, ağ değişimi ve tam ekrandan dönüş sırasında siyah kare, kapanma ve uzun bekleme olup olmadığına bakın.

**Geri dönüş** için oyunu kapatıp [2.1.18 paketinin](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.18) KUR.bat dosyasıyla aynı oyun klasörünü seçin.

[Dal envanteri ve temizlik](../../DAL-ENVANTERI.md) · [Silinen 34 geçici dosyanın listesi](gecici-dosyalar.tsv)
