#pragma once
#include "Trace.h"
namespace LemmyTrace
{
inline void draw()
{
    auto fn = endpoint();
    if (!fn || !ImGui::TreeNode("Lemmylevni | XeFG gecikme (deneysel)"))
        return;
    const unsigned old = mode.load();
    bool log = (old & 1) != 0, gate = (old & 2) != 0, vrr = (old & 4) != 0;
    ImGui::TextWrapped("Yalniz bu oturum. Varsayilan kapali. Kayit durunca tum deneyler kapanir.");
    ImGui::Checkbox("Asama kaydi (OptiScaler64)", &log);
    if (log)
    {
        if (ImGui::Checkbox("Uyarlamali giris beklemesi", &gate) && gate)
            vrr = false;
        ImGui::TextWrapped("Tek is parcaciginda duzenli giris ve yeterli bosluk aranir. Yeni FPS siniri koymaz.");
        if (ImGui::Checkbox("VRR denemesi (FreeSync)", &vrr) && vrr)
            gate = false;
        ImGui::TextWrapped("Yalniz VRR etkin ekranda deneyin. Interval 0 yirtilma yapabilir. Zorlanmis VSync ayari korunur.");
        ImGui::Text("Gerceklesen bekleme: %u us | Son XeFG cikisi: %u", fn(91,0,0), fn(92,0,0));
        ImGui::Text("Kayip kayit: %u | VRR istegi uygulandi: %s", fn(93,0,0), fn(94,0,0) ? "evet" : "hayir");
        if (fn(95,0,0)) ImGui::TextWrapped("Kayit acilamadi veya boyut sinirina ulasildi. Deney durdu.");
    }
    const unsigned next = log ? 1u | (gate ? 2u : 0u) | (vrr ? 4u : 0u) : 0u;
    if (next != old)
    {
        fn(90, next, 0);
        mode.store(next);
    }
    ImGui::TreePop();
}
}
