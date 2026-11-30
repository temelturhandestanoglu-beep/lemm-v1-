# M1 — varsayılan menüde ölçüm zamanlaması

Bağlayıcı devam talimatındaki iki çağrı, `MenuCommon::UpdateRenderTiming` fonksiyonunun `OverlayMenu=true` dalında `lastTime = now;` satırının hemen altına eklendi. Başka üretim kodu değişmedi. `OverlayMenu=false` dalı ve mevcut `MenuCommon::Present` gövdesi referansla bayt bayt aynıdır.

RED: `ddf833d7` üzerinde varsayılan menüde 3.593 adet 16,7 ms kare (60.003,1 ms) sonunda ölçüm aktif kalır; özet ve dosya yoktur. Dört davranış vakasının overlay açık ikisi beklenen nedenle başarısızdır, diğer ikisi ve iki kaynak sözleşmesi geçer.

GREEN: Aynı assertion'lar dört davranış vakasını ve iki kaynak sözleşmesini geçirir. Gerçek Measure/Finish fonksiyon girişleri sayılır; bitiş bir kez, yedi satır, bir dosya, `Active=false`; sonraki kareler dosyayı yeniden yazmaz. Aynı zaman damgasındaki yinelenen çağrı da giriş sayacıyla gözlenir. Stall heartbeat gerçek başlıktan çalışır; Windows modül sabitleme/sürücü sınırı CPU fixture'ıdır.

Mevcut C2 15/15; E4 15/15 eski vaka, 6/6 deneysel vaka ve 15/15 kapalı-eşitlik karşılaştırması geçti. Bunlar ayrı kontrol kümeleridir ve tek bağımsız toplam diye toplanmaz.

Tam CPU kabulü donmuş kaynak commit'inde ayrıca koşulur; sonucu yama dalındaki `checkpoints/M1.json` kaydı taşır. Derleme, kurucu ve yayın kabulü D kayıtlarıyla ayrıdır. Windows, fiziksel GPU ve oyun testi yapılmadı.

Kaynak taze GitHub 1.1.4 kaynak ZIP'i ve 11 yama ile yeniden kuruldu; hedef tree `e3af139eb445edd895581c95d68dccfac86e5bbe` birebir doğrulandı. Doğrudan hedef kaynak ZIP indirmesi iki zaman aşımından sonra tekrar denenmedi.
