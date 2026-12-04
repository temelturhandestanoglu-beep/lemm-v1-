# Lemmylevni 1.1.8: OpenNR FG taşımasıyla emekliye ayrılan testler

Karar: Mustafa, 4 Aralık 2026. 1.1.8, Lemmylevni'nin kare üretimi (FG) mekanizmasını OpenNR v0.7.1'inkiyle değiştirdi ("Opennrnin komple fg mekanizmasıni entegre et"). Eski FG koduna bağlı testlerin gerekçesiyle emekliye ayrılması da açıkça onaylandı ("eski FG koduna bağlı olanları gerekçesiyle emekliye ayır, yeni davranış için test yaz").

Aşağıdaki testler artık var olmayan Lemmylevni FG kodunu sınıyordu: kaldırılan fonksiyonlar, üyeler ya da kaynak metni. İş akışlarından çıkarıldılar; dosyaları tarih için `tests/` içinde duruyor. Gevşetilmediler: sınadıkları kod artık derlenmiyor.

Tüm testler yerelde (CPU, GPU yok) çalıştırılarak listelendi: `birim-testleri`, `birim-testleri-116`, `bridge-117`. Yerelde ortam yüzünden kalanlar (pwsh yok, sığ git klonu, yazılımsal Vulkan) aynı sonuçla 1.1.8 tabanında (b54a869a) ve son yeşil sürümde (ea3f4cb3) de kalıyor; CI'da geçiyorlar ve burada sayılmadı.

## Emekliye ayrılan testler

| Test | Alan | Sınadığı eski kod |
|---|---|---|
| source_continuity_140 | köprü ve FG kancaları | Lemmylevni FinalImageHistory present/follow continuity of the old FG hooks |
| swapchain_interfaces_140 | FG takas zinciri | Lemmylevni reprojection/FG swapchain wrappers (OpenNR's replaced them) |
| swapchain_lifetime_140 | FG takas zinciri | resize/release hardening of Lemmylevni's FG_Hooks (OpenNR's FG_Hooks replaced it) |
| test_acceptance103_faults | XeFG çıkışı | XeFG_Dx12::EvaluateStateUnderLock and its fault acceptance |
| test_anr_bridge_markers | FG kancaları | Lemmylevni FG_Hooks Streamline marker ordering for ANR |
| test_anr_dispatch_token159 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common slFrameId dispatch token |
| test_anr_guide_hold | DLSSG çıkışı (ANR/Daniel MFG) | ANR guide hold (the present gate removed in 1.1.8) |
| test_anr_guide_poll1173 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Dx12::ReleaseGuideHold polling (ANR guide hold, removed) |
| test_anr_live_options2381 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common live options and temporal camera |
| test_anr_tag_state158 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Dx12::SetResource tag state |
| test_bridge_final_release_157 | D3D11 köprüsünün FG bloğu | the live provider switch retirement in the bridge (dead code, removed) |
| test_daniel_cache_boundaries_s7 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Dx12::FreeForHostSwitch and Daniel options cache |
| test_daniel_capi_retirement | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common FFX swapchain owner registry |
| test_daniel_dispatch_options | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common Daniel dispatch options |
| test_daniel_idle24 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common::ApplyOptions idle calls |
| test_daniel_inner_nonblocking | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG MatchDlssgSource non-blocking Daniel path |
| test_daniel_menu_lease | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common::ApplyOptions menu lease |
| test_daniel_nonblocking_config_s12 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common::ApplyOptions non-blocking config |
| test_daniel_options_cache_s7 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common Daniel options cache |
| test_daniel_pending_retirement | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common::ApplyOptions pending retirement |
| test_daniel_present_failure | DLSSG çıkışı (ANR/Daniel MFG) | Daniel present failure through DLSSG_Common |
| test_daniel_wrapped_present | takas zinciri sarmalayıcısı | Daniel guide-safety present gate in the swapchain wrapper (removed in 1.1.8) |
| test_dx12_ordered_guides1173 | FG kancaları | DX12 ordered guide hand-off (1.1.7.3, never released; removed with the old FG hooks) |
| test_dynamic_cap_resume116 | XeFG çıkışı | Lemmylevni XeFG_Dx12 dynamic cap resume |
| test_dynamic_mfg | XeFG çıkışı | XeFG_Dx12::CapturePresentTicket dynamic MFG |
| test_f5_confidence102 | DX12 son görüntü FG beslemesi | xefg::GuideQuality in the old FinalImageFrameGen |
| test_f5_continuity | D3D11 köprüsünün FG bloğu | FinalImageHistory observation in the bridge |
| test_f5_native_recovery_reset | DX12 son görüntü FG beslemesi | F5 recovery through FinalImageHistory and the old cut owner (covered now by test_guide_policy118 and test_final_image_policy118) |
| test_fault_evidence_integration_hf6 | FG kancaları | forwardOriginal fault evidence in the old FG hooks |
| test_fg_guide_identity_22 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Dx12::Deactivate guide identity |
| test_fg_hud_alpha158 | FG gölgelendiricileri | Lemmylevni RenderUI shader selector (OpenNR's RUI replaced it) |
| test_fg_motion_scale158 | DLSSG çıkışı (ANR/Daniel MFG) | TemporalCamera::ResolveMotionScale in DLSSG_Common |
| test_fg_nr_combinations238 | XeFG/DLSSG | FG ring-index combinations of the old providers |
| test_fg_owned_proxy236 | IFGFeature temeli | IFGFeature_Dx12::ReleasePresentCommandLists |
| test_fg_present_lock_hf7 | XeFG çıkışı | XeFG shared-owner harness, present-lock cases |
| test_fg_projection158 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common::SetConstants projection |
| test_fg_source_timing159 | D3D11 köprüsünün FG bloğu | old bridge guide/timing block |
| test_fg_tag_reject_log116 | D3D11 köprüsünün FG bloğu | XeFG tag-reject log (XeFGRejectReport) |
| test_fg_temporal_camera158 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common temporal camera resolution |
| test_final_image_retire116 | XeFG çıkışı | XeFG final-image retirement (XeFGFinalImageRetire) |
| test_frame_contract102 | Streamline FG girişi (çok görüş alanlı yol) | Sl_Inputs modern route |
| test_fsr_conversion103 | IFGFeature temeli | Dx12Resource receipt/copyProducer103 |
| test_fsr_inputs103 | FSR FG çıkışı | FSRFG_Dx12::ConfigureInputs103 |
| test_fsr_owned_slots103 | IFGFeature temeli | IFGFeature_Dx12::OwnedRecordingRoom103 |
| test_fsr_pacing_reset24 | FSR FG çıkışı | Lemmylevni FSRFG frame pacing reset (OpenNR's FSR FG reads the pacing settings itself) |
| test_host_fg_switch | FG kancaları | host FG queue ownership in the old FG hooks |
| test_hudfix_conversion103 | Hudfix | Lemmylevni Hudfix_Dx12 conversions (OpenNR's Hudfix replaced it) |
| test_ifg_copy_consumers103 | IFGFeature temeli | PresentedRate observation in IFGFeature |
| test_mochi110_xefg_admission_status | XeFG çıkışı | XeFG admission status |
| test_mochi_presented_telemetry | XeFG çıkışı | XeFG_Dx12::ResetPresentState telemetry |
| test_native_debug103 | Streamline FG girişi (çok görüş alanlı yol) | native motion debug through Sl_Inputs modern route |
| test_native_debug_retirement103 | FG kancaları | native debug resize forwarding in the old FG hooks |
| test_native_guide_diagnostics2382 | DX12 son görüntü FG beslemesi | native guide diagnostics of the old FinalImageFrameGen |
| test_native_guide_lease2382 | DX12 son görüntü FG beslemesi | native guide lease of the old FinalImageFrameGen |
| test_native_guide_metrics2382 | DX12 son görüntü FG beslemesi | native guide metrics and cut key |
| test_native_vk_admission23 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common Vulkan admission |
| test_ngx_retirement_s12 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common::ApplyOptions NGX retirement |
| test_ngx_retirement_s12_dx11 | DLSSG çıkışı (ANR/Daniel MFG) | DLSSG_Common::ApplyOptions NGX retirement (DX11) |
| test_nonblocking_present21 | FG kancaları | dlssgPresent block of the old FG hooks |
| test_provider_consumers103 | XeFG çıkışı | XeFG_Dx12::TagStoredResource |
| test_sl_color103 | Streamline FG girişi (çok görüş alanlı yol) | Sl_Inputs modern route colour |
| test_sl_native103 | Streamline FG girişi (çok görüş alanlı yol) | Sl_Inputs modern route native |
| test_streamline_present_boundary102 | Streamline FG girişi (çok görüş alanlı yol) | Sl_Inputs modern route present boundary |
| test_streamline_status_s6 | Streamline FG girişi (çok görüş alanlı yol) | Sl_Inputs modern route status |
| test_xefg_admission_recovery1172 | XeFG çıkışı | XeFG admission recovery |
| test_xefg_batch_status | XeFG çıkışı | XeFG_Dx12::AcknowledgeFinalImage batch status |
| test_xefg_fallback116 | XeFG çıkışı | XeFG SetEnabled fallback and recovery |
| test_xefg_guides158 | Streamline FG girişi (çok görüş alanlı yol) | Sl_Inputs modern route guides |
| test_xefg_lifecycle_failures | XeFG çıkışı | XeFG lifecycle failure paths |
| test_xefg_menu_retirement | XeFG çıkışı | XeFG menu retirement |
| test_xefg_nonblocking_admission_s12 | FG kancaları | XeFG non-blocking admission in the old FG hooks |
| test_xefg_present_safety22 | FG kancaları | XeFG present safety in the old FG hooks |
| test_xefg_recovery_1472 | XeFG çıkışı | XeFG recovery |
| test_xefg_recovery_liveness | XeFG çıkışı | XeFG recovery liveness |
| test_xefg_shared_owner104 | XeFG çıkışı | XeFG shared owner harness |
| test_xefg_shutdown_s8 | XeFG çıkışı | XeFG shutdown |
| test_xefg_tag_reject116 | XeFG çıkışı | XeFG_Dx12::SetResourceInternal tag-reject reasons |
| xefg_cut_event_140 | XeFG çıkışı | XeFG cut event |
| xefg_cut_ownership_140 | son görüntü yolu | XeFG cut ownership in the old final-image path |
| xefg_streamline_input_140 | Streamline FG girişi (çok görüş alanlı yol) | Sl_Inputs modern route XeFG input |
| xefg_upscaler_projection_145 | XeFG çıkışı | xefg::Projection in the old upscaler input |
| dynamic_mfg_invariants1171 | XeFG çıkışı | Lemmylevni XeFG_DynamicCount sample layout (OpenNR's replaced it) |

## Kısmen emekliye ayrılan durumlar

| Test | Çıkan durumlar | Neden |
|---|---|---|
| test_dlssg_present_marker_boundary | deferred, repeated-deferred, guide-deferred, later-owner-reentry | Takas zinciri sarmalayıcısındaki Daniel kılavuz güvenlik kapısını sürüyorlardı; kapı 1.1.8'de kaldırıldı. Kalan 30 durum çalışıyor. |
| test_shader_helper_lifetime103 | stats_pending, stats_discarded, stats_closed, stats_unknown, stats_removed, stats_completed | Lemmylevni'nin Reproject_Dx12 istatistik ömrünü sınıyorlardı; OpenNR'nin yeniden projeksiyon gölgelendiricisi onun yerini aldı. Beklenen durum sayısı 34'ten 28'e indi. |
| test_xess_supplied22 | release; recreate içindeki reddedilen bırakma adımı | OpenNR'nin IFGFeature'ında FG bağlamını bırakmak başarısız olamıyor (`void DestroyFGContext`). Başarısız oluşturmadan sonra yeniden oluşturma hâlâ sınanıyor. |
| test_depth_perf25 (test_depth_perf24 üzerinden) | caller-dlssg, caller-anr, caller-daniel; caller-alias'taki sağlayıcı etiketi | 1.1.7.3'ün DX12 sıralı kılavuz günlüğündeki sağlayıcı etiketini sınıyorlardı; bu günlük eski FG kancalarıyla birlikte gitti. Derinlik takibi durumları çalışıyor. |

## Yeni koda uyarlanan testler

- **test_fsr_admission_1472:** Kılavuzu okuyan kuyruk artık FG'nin kendi kuyruğu (IFGFeature::GetCommandQueue). Ayrı ve değişebilen bir sağlayıcı okuyucusu yok. Gecikmeli örnek, kılavuz kirası altında bu kuyrukla etiketleniyor.
- **test_guide_policy118:** Köprü, FG anahtarını (FG ya da OpenFG) `fgOn` olarak okuyor. Etiket bloğu OpenNR'ninki: kılavuzu verilmeyen kare her zaman "sıfırla" ile gidiyor, OpenFG optik akış kesimlerinde geçmişini koruyor. FG'yi yalnız dokusu hiç olmayan kare kapatıyor.
- **test_custom_fg_runtime, test_daniel_nr_live_menu:** Taklit tiplere FGNvngxReplacement::OpenFG ve Nvngx_OpenFG eklendi.
- **test_nr_build_contract164:** Dosya sürümü 1.1.8.0.

## OpenNR'nin koduna taşınan Lemmylevni düzeltmeleri

Testleri bu düzeltmeleri yakaladı; testler yerinde kaldı.

- **FSRFG_Vk (1.1.6 H6):** Takas zinciri yeniden oluşturulacaksa acquire başarısız döndürülmüyor; bunun yerine iyi bir Present VK_SUBOPTIMAL_KHR döndürüyor (test_fsrfg_vk_outdated116).
- **FSRFG_Vk::QueryVersions (2.0):** SDK 2.x sorgusu canlı cihaz bağlamıyla ve doldurma kontrolüyle yapılıyor (test_ffx_vulkan_query20).
- **FG_Hooks (2.3):** GPU süre ölçümünde D3D11 bağlamı yalnız D3D11 özelliğine, kuyruk yalnız yerel D3D12 özelliğine gidiyor (test_upstream_stability23).
- **FG_Hooks.h (1.03):** Yeniden boyutlandırma özyineleme korumaları iş parçacığına özgü (test_native_owner103).
- **IFGFeature (1.04):** Sahiplenilmiş COM vekili, sarmaladığı yerel nesneyle referans sızdırmadan değiştiriliyor. IFGFeature_Dx12, XeFG_Dx12 ve FSRFG_Dx12'de geçerli (test_com_init104).
- **IFGFeature_Dx12 (1.03):** Arayüz ayırıcısı beklemesi Present'i 5 saniye bekletmiyor; meşgul yuva o kare için atlanıyor (test_gpu_retirement103).
- **IFGFeature_Dx12 (1.03):** Değiştirilen kopya tamponu GPU işi bitince bırakılıyor; başarısız yeniden boyutlandırma son kullanılabilir kopyayı tutuyor (test_gpu_copy_quarantine103).
- **DX12 son görüntü:** Oyunun kendi derinliği kılavuzlara gidiyor (1.3.1). Birlikte çalışma (interop), yabancı ve sahipsiz Present'ler yerel NR derinlik oturumuna dokunmadan dönüyor (test_depth_perf24, test_final_image_policy118).

## 1.1.8 davranışı için yeni testler

- **test_final_image_policy118:** DX12 son görüntüde OpenNR'nin besleme kuyruğu sahte bir FG ile çalıştırılıyor. Kılavuzu verilmeyen kare kendi dokuları ve "sıfırla" ile gidiyor; FG'yi yalnız dokusu olmayan kare kapatıyor; OpenFG'nin sıfırlama kuralı ve FG kapalıyken davranış da sınanıyor. Değiştirilmiş kaynakla kırmızı olduğu denendi.
- **test_fg_port118:** Kaynak sözleşmesi. MFGUnlocker varsayılan olarak kapalı; Present'te kılavuz kapısı kalmadı; OpenFG ayarları, sınırları ve menü kapıları doğru; taşınan düzeltmeler yerinde.
- **test_guide_policy118** (uyarlandı): D3D11 köprüsünde BO2'nin 4K kare deseni, Off/On kesintisi olmadan oynatılıyor.

## Bu testlerle birlikte giden koruma

Aşağıdaki Lemmylevni FG korumaları OpenNR'nin kodunda yok ve taşınmadı. Oyunda karşılaşılırsa ayrıca ele alınmalı:

- XeFG'nin SDK kabul ve kurtarma mantığı.
- XeFG'nin son görüntü emekliliği.
- Etiket reddi raporu.
- XeFG Dynamic MFG sunum biletleri.
- Lemmylevni FG_Hooks'un takas zinciri yeniden boyutlandırma ve bırakma sertleştirmesi.
- Hudfix ve RenderUI dönüşümleri.
- Streamline'ın çok görüş alanlı ("modern") giriş yolu.
- DLSSG_Common'ın Daniel MFG ayar önbelleği.
- Yerel kılavuz tanılama günlükleri.
