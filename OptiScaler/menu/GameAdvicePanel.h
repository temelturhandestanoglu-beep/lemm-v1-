#pragma once
#include <menu/GameAdvice.h>
#include <bit>

// Called from the existing menu on its own thread. Use the same sample as Effective222.
namespace GameAdvice
{
inline void Panel(const Config& cfg, const State& state, const View& v, uint64_t now, bool tr)
{
    static Series series;
    auto t = [tr](const char* en, const auto* turkish) {
        return tr ? reinterpret_cast<const char*>(turkish) : en;
    };
    if (!ImGui::TreeNode(t("Game suggestions (preview)###gameAdvice",
                           u8"Oyuna göre öneri (önizleme)###gameAdvice")))
    {
        series.count = 0;
        return;
    }
    const auto line = [](const char* message) { ImGui::TextWrapped("%s", message); };
    const auto exe = Leaf(state.gameExe);
    if (SharedHost(exe))
        line(t("Shared legacy host. These suggestions cover this session only.",
               u8"Ortak oyun köprüsü. Öneriler yalnız bu oturum için geçerli."));
    else if (!state.gameName.empty() || !exe.empty())
        ImGui::TextWrapped("%s", !state.gameName.empty() ? state.gameName.c_str() : exe.data());
    else
        line(t("Unidentified game", u8"Oyun belirlenemedi"));
    const auto api = state.swapchainApi;
    const char* device = api == API::DX9 ? "DX9" : api == API::DX11 ? "DX11" : api == API::DX12 ? "DX12" :
                         api == API::Vulkan ? "Vulkan" : api == API::OpenGL ? "OpenGL" : "?";
    ImGui::TextWrapped("%s %s", t("Presentation", u8"Sunum"), device);
    const bool on = cfg.DlssNrEnabled.value_or_default() && cfg.MochizukiApplyModel.value_or_default();
    const bool sade = cfg.MochizukiRenoPassesMode.value_or_default() == 1 &&
                      !cfg.MochizukiRenoFastUseExtrapolation.value_or_default() &&
                      cfg.MochizukiRenoFastVariant.value_or_default() == 0;
    const float strength = cfg.MochizukiRenoFastStrength.value_or_default();
    const bool silver = cfg.MochizukiInt4.value_or_default();
    const uint64_t options = (uint64_t(std::bit_cast<uint32_t>(strength)) << 32) |
                             (uint64_t(api) << 8) | (unsigned(silver) << 1) | unsigned(sade);
    if (!on)
    {
        series.count = 0;
        line(t("No recommendation while NR or model output is off.",
               u8"NR veya model çıktısı kapalıyken öneri verilmez."));
    }
    else if (!series.Observe(v, now, options))
        line(t("Waiting for three matching current frames. Keep your settings.",
               u8"Üç tutarlı güncel kare bekleniyor. Ayarları koruyun."));
    else if (silver != bool(v.model.optimized) || (sade && v.model.pass != 7))
        line(t("Requested and active settings differ. Check the active model and pass first.",
               u8"İstenen ve etkin ayarlar farklı. Önce çalışan ağı ve geçişi kontrol edin."));
    else
    {
        switch (Recommend(v, sade, strength))
        {
        case Advice::KeepModel:
            line(t("Keep the active model. Silver Optimized has not been confirmed.",
                   u8"Etkin ağı koruyun. Silver Optimized doğrulanmadı."));
            break;
        case Advice::KeepChoice:
            line(t("Keep your pass. For a comparison try Sade 2.00 with the same model.",
                   u8"Geçiş seçiminizi koruyun. Karşılaştırma için aynı ağla Sade 2.00 deneyin."));
            break;
        case Advice::CompareTwo:
            line(t("If bright outlines or trails appear, compare Sade 2.00 in the same scene first.",
                   u8"Beyaz çizgi veya hareket izi görüyorsanız önce aynı sahnede Sade 2.00 ile karşılaştırın."));
            break;
        case Advice::Foveated:
            line(t("Foveated input blocks #503. For soft edges compare with foveation off, watching frame time.",
                   u8"Merkez ağırlıklı giriş #503'ü engelliyor. Kenarlar bulanıksa kare süresini izleyerek merkez ağırlığını kapalı deneyin."));
            break;
        case Advice::FinalImage:
            line(t("Final image. If colours drift, test tone matching only after confirming SDR and no upscaler.",
                   u8"Son görüntü yolu. Renk kayıyorsa ton ve renk eşlemeyi yalnız SDR ve yükseltmesiz görüntü doğrulandığında deneyin."));
            break;
        case Advice::NoGuides:
            line(t("Motion, depth or a required setting is missing. Leave #503 off.",
                   u8"Hareket, derinlik veya gerekli ayarlardan biri eksik. #503'ü kapalı tutun."));
            break;
        case Advice::AfterScale:
            line(t("After upscaling. Keep the current profile. Person protection requires pre-upscale input.",
                   u8"Yükseltme sonrası. Profili koruyun. Kişi koruması yükseltme öncesi veri gerektirir."));
            break;
        case Advice::Guided:
            line(t("Pre-upscale motion and depth present. Keep Sade. Compare #503 separately only for moving trails.",
                   u8"Yükseltme öncesinde hareket ve derinlik var. Sade'yi koruyun. #503'ü yalnız hareket izi için ayrı karşılaştırın."));
            break;
        }
        if (sade) ImGui::TextWrapped("%s %.2f", t("Selected Sade strength",u8"Seçili Sade gücü"), strength);
    }
    line(t("Preview only. Edit via NR > Passes mode and save when ready.",
           u8"Ayarlar değişmedi. NR > Geçiş modu bölümünden düzenleyin ve isterseniz kaydedin."));
    ImGui::TreePop();
}
}
