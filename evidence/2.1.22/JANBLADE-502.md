# Janblade #502 kararı

[70dbb4c270b7aa450e568d58a3d805f83b40f369](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass/commit/70dbb4c270b7aa450e568d58a3d805f83b40f369) ile düzeltilen erken yaşlandırma koşulunun 2.1.21 yerel yolunda eşdeğeri doğrulanmadı. Üretimde yaş sınırı, gönderim sırası ve gecikme ayarı değiştirilmedi.

Üst kaynakta `DlssNr_FinishedGameFrame.h` Vulkan görüntüsü için başlangıç sayacını taşıyor. `DlssNr_FinishedVk.cpp` gönderimden sonra `GuideRing::Submitted` çağırıyor. `DlssNr_FinishedVkRules.h` sayacı gönderimde ileri alıyor. DX12'de `DlssNr_Late.inl` içindeki `Submitted` aşaması `SubmissionEpoch` değerini yeniliyor. `DlssNr_FinishedReady.h` geç sunum yapan ama üretmeyen XeFG için ayrıca bir sunum payı tanıyor.

## Yerel çağrı yolu

1. SR girişinde `AmdBridge::Run` ilgili NGX parametrelerinden hareket ve derinliği alır. Boyut, alt dikdörtgen ve ölçek kabul edilmiyorsa geçersiz kılavuzu kullanmaz.
2. `MochizukiBackend::Record` kayıt anında sürmekte olan tek işin tanıtıcısını ve listeyi saklar. Bekleyen iş varken farklı bir liste ikinci bir iş kaydedemeyebilir. Bu özellikle ayrı bir yeni karede NR'siz çıkışa yol açabilir. Nedeni bekleyen önceki işin kullandığı kaynakları korumaktır. Sunum sayacını büyütmek bunu çözmez.
3. `LogicalList::Close` kaydı kapatır. `Execute` önce üreticiyi çalıştırır. `MochizukiCut::BetweenThunk` yalnız eşleşen listede bir kez devreye girer. Devam listesi ardından gönderilir. `AmdBridge::ExecuteBatch` sonunda `MochizukiBackend::Submitted` eşleşen işi teslim eder. Başka liste hedefi silemez.
4. GPU tamamlanması ayrıca işaret değeriyle izlenir. Kapanmış liste yeniden gönderilebilir. `ReadbackTicket` için hem geçerli işaret hem de yenilenmiş veya bırakılmış kayıt gerekir. `ListRecycled` iptalde liste ve iş kimliğini denetler.
5. Son görüntü yolunda `PresentExperimental::Frame` geçerli renkten hareketi ve varsa gerçek derinliği hazırlar. Gerçek derinlik yoksa sabit derinlik kullanılabilir. `SubmitOwnLists` kendi iki listesini kullanır. `frameOrigin.age` kasıtlı yeniden kullanılan ağ çıktısına aittir. `DlssNr_Dx12.cpp` içindeki `SubmissionEpoch` kullanımları oluşturma ile ilk çalıştırmayı ayırır. Burada Janblade'in sunum sayısıyla eski saydığı kılavuz havuzu yoktur.

## Kontrol

`python3 -IB tests/lemmylevni2/age502.py` ASan ve UBSan altında gerçek `LogicalList`, `MochizukiCut` ve `SourceWatch` kodunu sahte D3D12 nesneleriyle çalıştırdı. Dört FG durumu, beş kayıt önceliği, iptal ve tekrar gönderim için 80 akış geçti. Her akışta kayıt, kapatma, gönderim, GPU tamamlanması ve sunum ayrı sayaçlarla temsil edildi. İlgisiz ikinci liste önce gönderildi. 40 iş birer kez kuyruğa girdi. 40 iptalde çağrı yapılmadı. İki swapchain, 249/250 ms kesinti sınırı ve eski iptalin yeni işi silmemesi de doğrulandı.

Eski Janblade pencere formülü aynı sentetik zamanlara uygulandığında 40 geçerli işin 34'ünü reddederdi. Bu sayı Lemmylevni'de gözlenen düşüş sayısı değildir. Kayıt önceliği, XeFG bağlı fakat üretmiyor durumu ve 2×/3× ek sunumları bu testte zaman modeliyle temsil edilir. Gerçek kılavuz içeriği veya ekranda gösterilen kare ölçülmedi. `input217.py` ayrıca geçersiz veya eksik kılavuzları, reddedilen sinyali ve liste ömrünü sınar. Oyun içi bir boşluğu #502'ye bağlamak için gerçek kayıtta liste nesli, teslim ve sunum kimliklerinin eşleşmesi gerekir.
