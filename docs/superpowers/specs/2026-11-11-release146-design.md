# Lemmylevni 1.4.6 — birleşik teslim ve eski oyun FSR incelemesi

## Kullanıcının istediği sonuç

Paylaşılan son konuşmadan devam ederek 1.4.5 tam paketini son FG1 yamasıyla tek
1.4.6 kurulum paketinde birleştir. Manuel NR tonu ve NR komut listesi kilit
düzeltmesi korunur. Eski/upscaler bulunmayan oyunlarda gerçek FSR 4.1.2 hedefi
ayrıca ilerletilir; GTA IV DLSS-IV ve The Order portunun kaynak uygulamaları
karşılaştırılır. Kullanıcı bu işlemleri bu oturumda açıkça yetkilendirmiştir.

## Mevcut durum

1.4.5 tam paket SHA256: 3a7d44fff41c23776023cc26cf97788a807bfdcedfaebb60d3c3c1119f3d055d.
1.4.5 kaynak ZIP SHA256: 2879b1db72354af3fc803ab04cc909d3d5a75a532389e50785638cd2fa7eaf3b.
FG1 ZIP SHA256: 1b923d2b3d0d4afe60204330b4155f6182dc08c38352e23fb05a341eee20e028.
FG1 DLL SHA256: 9610135e29c13b195ac05530c2cfe069b33186c62788176c8767f6f8ba6a6ea5.
Kaynak 7901 dosya ve paket 1627 kritik dosya bu oturumda hash ile doğrulandı.

## Yaklaşım

Yeni kaynak kopyası ve ayrı release/1.4.6 dalı üzerinde çalışılır. Doğrulanmış
tam 1.4.5 kaynağına yalnız 03-XeFG-145-FG1.patch ve 04-FG1-Paketleme.patch
uygulanır; tarihsel 01/02 yamaları tekrar uygulanmaz. Tam paket içindeki kurucu
korunur. FG1'nin eski kurucu metadata'sı tam paketin üzerine kopyalanmaz.

Tercih edilen teslim: paket 1.4.6, doğrulanmış mevcut çekirdek 1.4.5-fg1.
Bu paketleme sürümü ile DLL derleme sürümünü ayrı gösterir ve gereksiz binary
değişikliğini önler. Gerçek runtime düzeltmesi yapılırsa yeniden derleme ve
yenilenmiş kanıt gerekir. Sürüm metnini DLL içinde elle yamalamak yapılmaz.

## Zorunlu davranışlar

- Mochizuki tek NR; Daniel/NeuralHub eklenmez.
- Mevcut XeMFG, MFG Unlocker ve XeFGFlipQueue=off korunur.
- x86 D3D11/DXGI oyun yolu D3D9 diye sınıflandırılmaz.
- Kullanıcı INI değerleri, mevcut yedek ve geri alma davranışı korunur.
- Türkçe kurulum ve kullanıcıya görünen yeni metinler.
- Native/Unknown sahiplikte generic legacy FSR otomatik açılmaz.
- FSR1/EASU, FSR 4.1.2 hedefinin yerine geçirilmez.
- CPU/kurucu/Windows hedef derleme/gerçek GPU kanıtları ayrı raporlanır.
- FSR dispatch yapılmadan çalışma veya performans kazancı ilan edilmez.

## FSR inceleme sınırı

Mevcut legacy yol yalnız son görüntüyü gözlemliyor; RuntimeDx12_141 Open/Record
üretim çağrısı yok. Sahne render ve output boyutları, gerçek uygulanmış jitter,
hareket kaynağı, HUD aşaması ve senkronizasyon taşınmıyor. Mevcut provider DLL
sürümü ayrıca doğrulanacak. Uygulanabilir, derlenebilir ve doğrulanabilir bir
runtime düzeltmesi bulunursa dahil edilir; yalnız politika/iskelet eklemek veya
güvenilir olmayan veriyle başarı bayrağı açmak çözüm sayılmaz.

## Kabul

Birleşik kurulum, x64 ve x86 D3D11/D3D9 yükseltme/geri alma, FG1'den ana pakete
geçiş, WinMM temiz kurulum, ayar koruma, bileşen hashleri ve bozulmuş paket ret
kontrolleri. Son arşiv CRC, tam manifest ve dosya hashleri. Paket ve tam kaynak
teslimi; Notion devam kaydı.
