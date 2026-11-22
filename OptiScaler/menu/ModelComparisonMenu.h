#pragma once
#include <imgui/imgui.h>
#include <telemetry/ModelComparison.h>

namespace Lemmylevni::UI
{
inline Telemetry::ModelCapture ModelComparisonRuns[2];
inline void DrawRuntimeModel(const MochizukiNrInfo* info, std::uint64_t now)
{
    if (!ImGui::CollapsingHeader("Çalışan model ve bellek durumu##LemmyModelIdentity")) return;
    if (!info) { ImGui::TextWrapped("%s", "Çalışan model: Doğrulanamadı"); return; }
    const auto model = Telemetry::ModelIdentity::FromInfo(*info);
    ImGui::TextWrapped("Çalışan model: %s", Telemetry::ModelName(model.kind));
    if (model.Resolved())
        ImGui::TextWrapped("Kare: %u × %u; ağ girdisi: %u × %u; hazırlanmış geçiş sınırı: %u",
            model.frameWidth,model.frameHeight,model.modelWidth,model.modelHeight,model.maxPasses);
    if (model.Verified()) {
        ImGui::TextWrapped("Model SHA-256: %s", model.baseSha.data());
        if (model.kind == MOCHIZUKI_NR_MODEL_INT4)
            ImGui::TextWrapped("INT4 ağırlık SHA-256: %s", model.auxiliarySha.data());
        ImGui::TextWrapped("%s", "Kimlik kaynağı: yükleme boyunca yazmaya karşı kilitlenen gerçek model dosyası");
    } else ImGui::TextWrapped("%s", "Model dosya kimliği: Doğrulanamadı");
    if (info->building) ImGui::TextWrapped("%s", "Yeni ağ hazırlanıyor; yukarıdaki kimlik kullanılmakta olan ağa aittir.");
    const bool memoryFields=info->struct_size >= offsetof(MochizukiNrInfo,memory_retry_tick)+sizeof(info->memory_retry_tick);
    if (!memoryFields || !info->memory_observed_tick || now < info->memory_observed_tick || !(info->memory_flags & 1u)) {
        ImGui::TextWrapped("%s", "VRAM bütçe ölçümü: Ölçülemedi");
        if (memoryFields && (info->memory_flags & 2u))
            ImGui::TextWrapped("%s", "Tanılama için yapay bellek bütçesi kullanılıyor.");
    } else {
        constexpr double MiB=1024.0*1024.0;
        ImGui::TextWrapped("Son VRAM kabul kontrolü: kullanım %.0f MiB, süreç bütçesi %.0f MiB, ek ihtiyaç tahmini %.0f MiB",
            info->memory_usage_bytes/MiB,info->memory_budget_bytes/MiB,info->memory_required_bytes/MiB);
        ImGui::TextWrapped("Kontrol yaşı: %.1f sn; kaynak: D3DKMT süreç bellek bütçesi", double(now-info->memory_observed_tick)/1000.0);
    }
    if (memoryFields && info->memory_reason) {
        ImGui::TextWrapped("%s", info->memory_reason==1 ? "Bellek bütçesi yeni kaynakları karşılamıyor." : "GPU bellek ayırma işlemi başarısız oldu.");
        ImGui::TextWrapped("%s", "Kullanıcı ayarları korunur; çalışma zamanı uygun olduğunda yeniden dener veya görüntüyü işlemeden geçirir.");
        if (info->memory_retry_tick > now)
            ImGui::TextWrapped("Bir sonraki denemeye en az %.1f sn kaldı.", double(info->memory_retry_tick-now)/1000.0);
        else if (info->memory_reason==3)
            ImGui::TextWrapped("%s", "Yeniden denemek için ölçülen gerçek VRAM bütçesinde kararlı boş alan bekleniyor.");
        else if (!info->memory_retry_tick && info->memory_reason==2)
            ImGui::TextWrapped("%s", "Bu kaynak yapılandırması için yeniden denemeler durdu; ayar veya çözünürlük değişimi bekleniyor.");
    }
}
inline const char* CaptureText(Telemetry::CaptureState state)
{
    using Telemetry::CaptureState;
    switch (state) {
    case CaptureState::Recording: return "Ölçüm sürüyor";
    case CaptureState::Complete: return "Kayıt tamamlandı";
    case CaptureState::ContextChanged: return "Kaynak, çözünürlük, profil veya bağlam değişti; kayıt iptal edildi";
    case CaptureState::Disabled: return "Telemetri kapandı; kayıt iptal edildi";
    case CaptureState::TimedOut: return "Ölçüm durdu; en az 30 örnek varsa istatistik gösterilir";
    default: return "Kayıt yok";
    }
}
inline void DrawModelComparison(const Telemetry::Snapshot& neural, double now)
{
    auto& runs = ModelComparisonRuns;
    static char labels[2][96] = { "A", "B" };
    if (!neural.enabled) { for (auto& run : runs) run = {}; return; }
    for (auto& run : runs) run.Observe(neural, now);
    if (!ImGui::CollapsingHeader("Model ve ayar kıyaslama kayıtları##LemmyModelComparison")) return;
    ImGui::TextWrapped("A ve B için aynı sahne, çözünürlük ve kamera konumunu kullanın. Modeli veya bir ayarı değiştirdikten sonra yeni kaydı başlatın; kayıt sırasında ayar değiştirmeyin.");
    ImGui::TextWrapped("Kayıt etiketi serbesttir. Model kimliği, tamamlanan GPU aralığında gerçekten kullanılan ağdan alınır; eski çalışma zamanlarında doğrulanamayabilir. Ölçüm, menü açıkken gözlenen farklı NR GPU kuyruk aralıklarını toplar. Menü yükü sonucu etkileyebilir. FPS kazancı veya görüntü kalitesi ölçümü değildir.");
    for (int i = 0; i < 2; ++i) {
        ImGui::PushID(i);
        auto& run = runs[i];
        const bool recording = run.State() == Telemetry::CaptureState::Recording;
        ImGui::BeginDisabled(recording);
        ImGui::InputText("Kullanıcı kayıt etiketi", labels[i], sizeof labels[i]);
        ImGui::EndDisabled();
        ImGui::BeginDisabled(recording || !neural.enabled || !neural.context || !neural.neuralMs.known);
        if (ImGui::Button(i == 0 ? "A kaydını başlat" : "B kaydını başlat")) {
            runs[1-i].Stop();
            run.Start(labels[i], neural, now);
        }
        ImGui::EndDisabled();
        if (recording) {
            ImGui::SameLine();
            if (ImGui::Button("Kaydı durdur")) run.Stop();
        }
        ImGui::TextWrapped("%s — %zu / 120 örnek", CaptureText(run.State()), run.Count());
        ImGui::TextWrapped("Kayıttaki model: %s; dosya kimliği: %s", Telemetry::ModelName(run.Identity().kind),
            run.Identity().Verified() ? "Doğrulandı" : "Doğrulanamadı");
        const auto s = run.Statistics();
        if (s.known) {
            ImGui::TextWrapped("Ortalama %.3f ms; ortanca %.3f ms; p95 %.3f ms; en yüksek %.3f ms", s.mean, s.median, s.p95, s.maximum);
            if (ImGui::Button("Ölçüm JSON'unu panoya kopyala")) ImGui::SetClipboardText(run.Json().c_str());
        } else ImGui::TextUnformatted("Karşılaştırılabilir ölçüm: Ölçülemedi");
        ImGui::Separator();
        ImGui::PopID();
    }
    const auto a = runs[0].Statistics(), b = runs[1].Statistics();
    if (a.known && b.known && a.median > 0)
        ImGui::TextWrapped("B kaydının ortanca NR kuyruk süresi farkı: %+.2f%% (A kaydına göre)", (b.median / a.median - 1) * 100);
}
} // namespace Lemmylevni::UI
