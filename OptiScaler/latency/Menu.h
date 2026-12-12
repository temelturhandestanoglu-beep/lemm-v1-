#pragma once
#include "Trace.h"
namespace LemmyTrace
{
inline void draw()
{
    auto fn = endpoint();
    if (!fn || !ImGui::TreeNode("Lemmylevni | XeFG gecikme (deneysel)"))
        return;
    if (fn(95, 0, 0))
    {
        mode.store(0);
        ImGui::TextWrapped("Kayit durdu. Dosya veya boyut sinirini kontrol edin. Deneyler kapali.");
        ImGui::TreePop();
        return;
    }
    const unsigned old = mode.load();
    bool log = (old & 1) != 0, gate = (old & 2) != 0, vrr = (old & 4) != 0;
    ImGui::TextWrapped("Yalniz bu oturum. Kayit durunca tum deneyler kapanir.");
    ImGui::Checkbox("Asama kaydi (OptiScaler64)", &log);
    if (log)
    {
        if (ImGui::Checkbox("Uyarlamali giris beklemesi", &gate) && gate)
            vrr = false;
        ImGui::TextWrapped("Ayni is parcaciginda duzenli giris ve yeterli bosluk aranir. FPS siniri koymaz.");
        if (ImGui::Checkbox("VRR denemesi (FreeSync)", &vrr) && vrr)
            gate = false;
        ImGui::TextWrapped("Yalniz VRR etkin ekranda deneyin. Yirtilma olabilir. Zorlanmis VSync korunur.");
        ImGui::Text("Son bekleme: %u us | Son XeFG cikisi: %u", fn(91, 0, 0), fn(92, 0, 0));
        ImGui::Text("Kayip kayit: %u | VRR istegi: %s", fn(93, 0, 0), fn(94, 0, 0) ? "evet" : "hayir");
        const unsigned depth = fn(96, 0, 0);
        if (depth)
            ImGui::Text("DXGI sunum sayaci farki: %u", depth - 1);
        else
            ImGui::TextUnformatted("DXGI sunum sayaci farki: bilinmiyor");
        ImGui::Text("FG sayac uyarisi kosulu: %u | Bekleme uygulanan kare: %u", fn(97, 0, 0), fn(98, 0, 0));
        if (fn(99, 0, 0))
            ImGui::TextWrapped("Sunum hatasi nedeniyle VRR denemesi durduruldu.");
    }
    const unsigned next = log ? 1u | (gate ? 2u : 0u) | (vrr ? 4u : 0u) : 0u;
    if (next != old)
    {
        const unsigned failed = fn(90, next, 0);
        mode.store(failed ? 0u : next);
    }
    ImGui::TreePop();
}
} // namespace LemmyTrace
