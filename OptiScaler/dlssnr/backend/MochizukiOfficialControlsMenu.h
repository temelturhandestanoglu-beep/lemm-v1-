#pragma once
#include "LemmylevniControls.h"
#include <imgui/imgui.h>
#include <map>

namespace DlssNr::LemmylevniControls {
namespace OfficialMenu {
inline bool LayerSection(const std::string& name) {
    return name.size() >= 6 && name.size() <= 9 && name.compare(0, 5, "layer") == 0 &&
        name.find_first_not_of("0123456789", 5) == std::string::npos && std::stoi(name.substr(5)) > 0;
}
inline bool FirstSection(const std::string& name) {
    // read_chain uses its first global section and last whole LayerN section.
    return name == "renodx" || name == "wilsjo2" || name == "nrcontrol" || name == "inspect" || name == "hudfix";
}
inline std::string PutControl(const std::string& text, const std::string& section,
                              const std::string& key, const std::string& value) {
    const auto wanted = mochi::settings110::Lower(section);
    const bool first = FirstSection(wanted);
    if (!first && !LayerSection(wanted)) return mochi::settings110::Put(text, section, key, value);
    size_t offset = 0, start = std::string::npos, end = text.size();
    bool inside = false;
    for (const auto& line : mochi::settings110::Lines(text)) {
        const auto content = mochi::settings110::Content(line.text);
        if (!content.empty() && content.front() == '[') {
            if (inside) { end = offset; inside = false; }
            const auto name = mochi::settings110::Lower(mochi::settings110::Trim(content.substr(1, content.find(']') - 1)));
            if (name == wanted && (!first || start == std::string::npos)) {
                start = offset; end = text.size(); inside = true;
            }
        }
        offset += line.text.size() + line.ending.size();
    }
    if (start == std::string::npos) return mochi::settings110::Put(text, section, key, value);
    auto lines = mochi::settings110::Lines(text.substr(start, end - start));
    bool found = false;
    const auto wantedKey = mochi::settings110::Lower(mochi::settings110::Trim(key));
    for (auto& line : lines) {
        const auto content = mochi::settings110::Content(line.text);
        const auto equal = content.find('=');
        if (equal == std::string::npos || mochi::settings110::Lower(mochi::settings110::Trim(content.substr(0, equal))) != wantedKey) continue;
        found = true;
        if (mochi::settings110::Trim(content.substr(equal + 1)) == value) continue;
        const auto rawEqual = line.text.find('=');
        const auto comment = line.text.find_first_of(";#", rawEqual + 1);
        line.text = line.text.substr(0, rawEqual + 1) + " " + value +
            (comment == std::string::npos ? "" : " " + line.text.substr(comment));
    }
    std::string part;
    for (const auto& line : lines) part += line.text + line.ending;
    if (!found) {
        const std::string newline = text.find("\r\n") == std::string::npos ? "\n" : "\r\n";
        const bool ended = !part.empty() && part.back() == '\n';
        if (!part.empty() && !ended) part += newline;
        part += key + " = " + value;
        if (ended || end != text.size()) part += newline;
    }
    return text.substr(0, start) + part + text.substr(end);
}
// A private draft: opening, dragging and tab changes never retire a running NR owner.
// SaveNativeConfig performs the existing locked compare-and-swap on explicit Apply.
struct Draft {
    std::string original, edited, status, selected;
    std::map<std::string, std::map<std::string, std::string>> values;
    std::map<std::string, std::vector<mochi::settings110::Entry>> ordered;
    std::vector<std::string> layers;
    bool loaded = false;
    double checked = -2;
    bool Pending() const { return loaded && original != edited; }
    void Index() {
        values.clear(); ordered.clear(); layers.clear();
        for (const auto& entry : mochi::settings110::Entries(edited)) {
            values[entry.section][entry.key] = entry.value;
            ordered[entry.section].push_back(entry);
        }
        // Empty sections also select the native layer chain. Duplicate LayerN sections:
        // the official reader uses the last entire section, not a merge of both.
        std::string activeLayer;
        std::map<int, std::string> numberedLayers;
        std::map<std::string, bool> firstSections;
        for (const auto& line : mochi::settings110::Lines(edited)) {
            const auto content = mochi::settings110::Content(line.text);
            if (content.empty()) continue;
            if (content.front() != '[') {
                const auto equal = content.find('=');
                if (!activeLayer.empty() && equal != std::string::npos) {
                    const auto key = mochi::settings110::Lower(mochi::settings110::Trim(content.substr(0, equal)));
                    const auto value = mochi::settings110::Trim(content.substr(equal + 1));
                    ordered[activeLayer].push_back({activeLayer, key, value});
                    const auto word = mochi::settings110::Lower(value);
                    // Native structural enum readers retain the previous valid value.
                    if (LayerSection(activeLayer) && key == "processing" && word != "renodx" && word != "wilsjo2") continue;
                    if (LayerSection(activeLayer) && key == "placement" && word != "before" && word != "after" && word != "present") continue;
                    values[activeLayer][key] = value;
                }
                continue;
            }
            activeLayer.clear();
            const auto section = mochi::settings110::Lower(mochi::settings110::Trim(content.substr(1, content.find(']') - 1)));
            if (FirstSection(section)) {
                if (!firstSections[section]) { activeLayer = section; values[section].clear(); ordered[section].clear(); firstSections[section] = true; }
                continue;
            }
            if (!LayerSection(section)) continue;
            const int number = std::stoi(section.substr(5));
            if (number > 0) { activeLayer = section; values[section].clear(); ordered[section].clear(); numberedLayers[number] = section; }
        }
        for (const auto& [number, section] : numberedLayers) { (void)number; layers.push_back(section); }
        if (std::find(layers.begin(), layers.end(), selected) == layers.end()) selected = layers.empty() ? "" : layers.front();
    }
    void Reload(const std::string* observation=nullptr) {
        checked = ImGui::GetTime();
        std::string text;
        if(observation){
            if(observation->empty()){loaded=false;return;}
            text=*observation;
        }else if(!ReadNativeConfig(text,status))return;
        original = edited = std::move(text); loaded = true; status.clear(); Index();
    }
    std::string Get(const std::string& section, const std::string& key, const char* fallback = "") const {
        const auto name = mochi::settings110::Lower(section);
        const auto s = values.find(name);
        if (s == values.end()) return fallback;
        const auto processing = s->second.find("processing");
        const bool wils = name == "wilsjo2" || (LayerSection(name) && processing != s->second.end() &&
            mochi::settings110::Lower(processing->second) == "wilsjo2");
        if (wils && key != "Network" && key != "Processing" && key != "Placement" && key != "ToggleKey") {
            // wilsjo2's auto/empty entries are no-ops, including after an earlier
            // explicit value of the same key. Keep its actual inherited value.
            std::string result = fallback;
            if (const auto entries = ordered.find(name); entries != ordered.end())
                for (const auto& entry : entries->second)
                    if (entry.key == mochi::settings110::Key(key) && !entry.value.empty() &&
                        mochi::settings110::Lower(entry.value) != "auto") result = entry.value;
            return result;
        }
        const auto k = s->second.find(mochi::settings110::Key(key));
        return k == s->second.end() ? fallback : k->second;
    }
    std::optional<bool> OptionalBool(const std::string& section, const std::string& key) const {
        std::optional<bool> result;
        if (const auto entries = ordered.find(mochi::settings110::Lower(section)); entries != ordered.end())
            for (const auto& entry : entries->second)
                if (entry.key == mochi::settings110::Key(key))
                    if (const auto parsed = mochi::settings110::Boolean(entry.value)) result = parsed;
        return result;
    }
    bool Bool(const std::string& section, const std::string& key, bool fallback) const {
        return OptionalBool(section, key).value_or(fallback);
    }
    double Number(const std::string& section, const std::string& key, double fallback, double lo, double hi) const {
        return mochi::settings110::Number(Get(section, key), fallback, lo, hi);
    }
    void Set(const std::string& section, const std::string& key, const std::string& value) {
        edited = PutControl(edited, section, key, value);
        const auto name = mochi::settings110::Lower(section);
        const auto actualKey = FirstSection(name) || LayerSection(name) ? mochi::settings110::Lower(mochi::settings110::Trim(key)) : mochi::settings110::Key(key);
        values[name][actualKey] = value;
        auto& entries = ordered[name];
        bool found = false;
        for (auto& entry : entries) if (entry.key == actualKey) { entry.value = value; found = true; }
        if (!found) entries.push_back({name, actualKey, value});
    }
    bool Wils() const {
        return selected.empty() ? !Bool("RenoDX", "Enabled", true) :
            mochi::settings110::Lower(Get(selected, "Processing", "RenoDX")) == "wilsjo2";
    }
    std::string Section() const { return selected.empty() ? (Wils() ? "wilsjo2" : "RenoDX") : selected; }
    std::string ProcessingKey(const char* suffix) const { return std::string(Wils() ? "" : "NR") + suffix; }
    int Placement() const {
        if (!selected.empty()) {
            const auto p = mochi::settings110::Lower(Get(selected, "Placement", "present"));
            return p == "before" ? 1 : p == "after" ? 0 : 2;
        }
        if (!Wils()) return int(Number("RenoDX", "NRHookPoint", 2, 0, 2));
        const auto before = OptionalBool("wilsjo2", "RunBeforeSR");
        return before ? (*before ? 1 : 0) : 2;
    }
    bool Fast() const {
        const auto value = mochi::settings110::Lower(Get(Section(), ProcessingKey("PassesMode"), "legacy"));
        return value == "fast" || value == "1";
    }
    int Method() const {
        if (Wils()) {
            const auto method = mochi::settings110::Lower(Get(Section(), "FastMethod"));
            if (method == "extrapolation") return 1;
            if (method == "feedback") return 2;
            if (method == "hybrid") return 3;
            if (method == "edit strength" || method == "editstrength") return 4;
        }
        return int(Number(Section(), ProcessingKey("FastMethod"), 0, 0, 4));
    }
    bool Reuse() const { return Bool(Section(), ProcessingKey("FrameReuse"), false); }
    void AddLayer() {
        const bool first = layers.empty();
        const auto from = Section();
        const bool wils = Wils();
        const int placement = Placement();
        const int number = first ? 1 : std::stoi(layers.back().substr(5)) + 1;
        if (number > 9999) { status = "Katman numarası sınırına ulaşıldı."; return; }
        const std::string target = "Layer" + std::to_string(number);
        // Preserve the current picture when materializing the implicit first layer.
        // A later clone starts disabled and has no shared toggle key.
        const auto keys = ordered[mochi::settings110::Lower(from)];
        const std::string newline = edited.find("\r\n") == std::string::npos ? "\n" : "\r\n";
        if (!edited.empty() && edited.back() != '\n') edited += newline;
        edited += newline + "[" + target + "]" + newline;
        for (const auto& entry : keys) {
            const auto& key = entry.key;
            if (key == "enabled" || key == "togglekey" || key == "processing" || key == "placement") continue;
            if (first && key == "network") continue; // A global processing key cannot become a model override.
            if (first && !wils && (key == "neuraluplift" || key == "nrtogglekey" || key == "nrhookpoint" ||
                key == "nroutputrect" || key.compare(0, 12, "nrscreenshot") == 0)) continue;
            if (first && wils && key == "runbeforesr") continue;
            edited += key + " = " + entry.value + newline;
        }
        Set(target, "Enabled", first ? "1" : "0");
        Set(target, "Processing", wils ? "wilsjo2" : "RenoDX");
        Set(target, "Placement", placement == 1 ? "before" : placement == 2 ? "present" : "after");
        Set(target, "ToggleKey", "");
        selected = mochi::settings110::Lower(target); Index();
        status = first ? "Mevcut görüntü ayarları ilk katmana kopyalandı. Uygula ile kaydedin." :
            "Yeni katman kapalı olarak kopyalandı. Çalıştırmak için katmanı ve çoklu katmanları açık seçip Uygula'ya basın.";
    }
};
inline Draft& State() { static Draft draft; return draft; }
inline void Check(Draft& d, const char* label, const std::string& section, const std::string& key, bool fallback) {
    bool value = d.Bool(section, key, fallback);
    if (ImGui::Checkbox(label, &value)) d.Set(section, key, value ? "1" : "0");
}
inline void Choice(Draft& d, const char* label, const std::string& section, const std::string& key,
                   const char* fallback, std::initializer_list<const char*> options) {
    const auto value = d.Get(section, key, fallback);
    if (ImGui::BeginCombo(label, value.c_str())) {
        for (const auto* option : options) {
            const bool active = mochi::settings110::Lower(value) == mochi::settings110::Lower(option);
            if (ImGui::Selectable(option, active)) d.Set(section, key, option);
            if (active) ImGui::SetItemDefaultFocus();
        }
        ImGui::EndCombo();
    }
}
inline void Enum(Draft& d, const char* label, const std::string& section, const std::string& key,
                 int fallback, const char* names, int maximum) {
    int value = int(d.Number(section, key, fallback, 0, maximum));
    if (ImGui::Combo(label, &value, names)) d.Set(section, key, std::to_string(value));
}
inline void Float(Draft& d, const char* label, const std::string& section, const std::string& key,
                  float fallback, float lo, float hi) {
    float value = float(d.Number(section, key, fallback, lo, hi));
    if (ImGui::SliderFloat(label, &value, lo, hi, "%.2f")) d.Set(section, key, mochi::settings110::Text(value));
}
inline void Integer(Draft& d, const char* label, const std::string& section, const std::string& key,
                    int fallback, int lo, int hi) {
    int value = int(d.Number(section, key, fallback, lo, hi));
    if (ImGui::SliderInt(label, &value, lo, hi)) d.Set(section, key, std::to_string(value));
}
inline void DrawNetwork(Draft& d) {
    Choice(d, "Genel model##Mochi010Model", "Network", "Model", "CC_SMALL_FP8",
        {"CC_SMALL_FP8", "CC_SILVER_AARDWOLD", "CC_SMALL_FP8_OPTIMIZED", "CC_SILVER_AARDWOLD_OPTIMIZED"});
    const auto model = mochi::settings110::Lower(d.Get("Network", "Model", "CC_SMALL_FP8"));
    const bool smallOptimized = model == "cc_small_fp8_optimized", silverOptimized = model == "cc_silver_aardwold_optimized";
    ImGui::BeginDisabled(!smallOptimized && !silverOptimized);
    const char* quality[] = {"Quality", "Balanced", "Performance", "Ultra Performance"};
    const auto section = smallOptimized ? "CC_SMALL_FP8_OPTIMIZED" : "CC_SILVER_AARDWOLD_OPTIMIZED";
    const auto saved = d.Get(section, "Layers", smallOptimized ? "0" : "3");
    auto level = mochi::settings110::Layers(saved, smallOptimized ? 0u : 3u);
    if (smallOptimized && level == 1) level = 0; // Native Small maps Balanced to Quality; do not rewrite the saved key.
    if (ImGui::BeginCombo("Optimized seviyesi##Mochi010OptimizedLayers", quality[level])) {
        for (unsigned i = 0; i < 4; ++i) {
            if (smallOptimized && i == 1) continue;
            if (ImGui::Selectable(quality[i], i == level)) d.Set(section, "Layers", std::to_string(i));
        }
        ImGui::EndCombo();
    }
    ImGui::EndDisabled();
    ImGui::TextWrapped("Optimized seviyeleri resmî 0.1.0 modelleridir. Eski Experimental / INT4 Mixed seçenekleri kaldırıldı. Model ve seviye ancak burada seçip Uygula'ya bastığınızda değişir.");
    Choice(d, "Geçmiş hassasiyeti##Mochi010HistoryPrecision", "Network", "History Precision", "16", {"16", "32"});
    Choice(d, "Bellekte tutma##Mochi010Residency", "Network", "Residency", "auto", {"auto", "resident", "offload", "minimal"});
    Check(d, "Bellek koruması##Mochi010MemoryGuard", "Network", "Memory Guard", false);
    Check(d, "Style Grade##Mochi010StyleGrade", "Network", "Style Grade", true);
    Check(d, "Style Grade hızlandırma##Mochi010StyleAcceleration", "Network", "Style Grade Acceleration", true);
    ImGui::TextDisabled("Style Grade hızlandırma destekleyen RDNA4 yolunda kullanılır.");
    Check(d, "Boyut değişiminde geçmişi taşı##Mochi010ResizeHistory", "Network", "Resize History", false);
    ImGui::TextWrapped("Resize History destekleyen Vulkan yeniden boyutlandırma yoluna aittir; D3D12 passthrough geçmiş taşımaz.");
    Choice(d, "Durum göstergesi##Mochi010OSD", "Network", "OSD", "switch", {"off", "switch", "always", "cost"});
}
inline void DrawLayers(Draft& d) {
    Check(d, "Çoklu katmanlar##Mochi010Layers", "NRControl", "Layers", false);
    ImGui::TextWrapped("Kapalıyken ilk LayerN çalışır; diğer katmanlar dosyada korunur. Katman yoksa mevcut genel görüntü ayarları kullanılır.");
    if (ImGui::BeginCombo("Düzenlenen katman##Mochi010Layer", d.selected.empty() ? "Genel ayarlar" : d.selected.c_str())) {
        for (const auto& layer : d.layers)
            if (ImGui::Selectable(layer.c_str(), d.selected == layer)) d.selected = layer;
        ImGui::EndCombo();
    }
    if (ImGui::Button(d.layers.empty() ? "Mevcut ayarlardan katman oluştur##Mochi010AddLayer" : "Kapalı katman kopyası ekle##Mochi010AddLayer")) d.AddLayer();
    if (!d.selected.empty()) {
        Check(d, "Katman açık##Mochi010LayerEnabled", d.selected, "Enabled", true);
        Choice(d, "Katman modeli##Mochi010LayerModel", d.selected, "Network", "",
            {"", "CC_SMALL_FP8", "CC_SILVER_AARDWOLD", "CC_SMALL_FP8_OPTIMIZED", "CC_SILVER_AARDWOLD_OPTIMIZED"});
        ImGui::TextDisabled("Boş katman modeli genel model seçimini izler.");
    }
    int processing = d.Wils() ? 1 : 0;
    if (ImGui::Combo("İşleme##Mochi010Processing", &processing, "RenoDX\0wilsjo2\0")) {
        if (d.selected.empty()) d.Set("RenoDX", "Enabled", processing ? "0" : "1");
        else d.Set(d.selected, "Processing", processing ? "wilsjo2" : "RenoDX");
    }
    int placement = d.Placement();
    if (ImGui::Combo("Çalışma yeri##Mochi010Placement", &placement, "Yükseltici sonrası\0Yükseltici öncesi\0Present\0")) {
        if (d.Reuse() && placement != 2) d.status = "Frame Reuse açıkken Present gerekir. Önce Frame Reuse'u kapatın.";
        else if (!d.selected.empty()) d.Set(d.selected, "Placement", placement == 1 ? "before" : placement == 2 ? "present" : "after");
        else if (d.Wils()) d.Set("wilsjo2", "RunBeforeSR", placement == 1 ? "1" : placement == 2 ? "auto" : "0");
        else d.Set("RenoDX", "NRHookPoint", std::to_string(placement));
    }
}
inline void DrawFrames(Draft& d) {
    const auto section = d.Section();
    const auto key = [&](const char* name) { return d.ProcessingKey(name); };
    ImGui::Text("Düzenlenen: %s (%s)", section.c_str(), d.Wils() ? "wilsjo2" : "RenoDX");
    bool fast = d.Fast();
    if (ImGui::Checkbox("Resmî Fast geçişleri##Mochi010Fast", &fast)) {
        if (fast && d.Method() == 0 && d.Reuse()) d.status = "Interleaved ile Frame Reuse birleşmez. Önce birini kapatın.";
        else d.Set(section, key("PassesMode"), fast ? "fast" : "legacy");
    }
    int method = d.Method();
    ImGui::BeginDisabled(!d.Fast());
    if (ImGui::Combo("Resmî Fast yöntemi##Mochi010FastMethod", &method, "Interleaved\0Extrapolation\0Feedback\0Hybrid\0Edit strength\0")) {
        if (method == 0 && d.Reuse()) d.status = "Interleaved ile Frame Reuse birleşmez. Frame Reuse seçiminiz korundu.";
        else d.Set(section, key("FastMethod"), std::to_string(method));
    }
    method = d.Method();
    if (method == 0) {
        Integer(d, "Interleaved geçişleri##Mochi010InterleavedPasses", section, key("FastInterleavedPasses"), 3, 2, 8);
        Integer(d, "Interleaved yöntemi##Mochi010InterleavedPreset", section, key("FastInterleavedPreset"), 1, 1, 2);
        Check(d, "Derinlikle yeni yüzey denetimi##Mochi010DepthDisocclusion", section, key("FastInterleavedDepthDisocclusion"), true);
    } else if (method == 4) Float(d, "Edit strength##Mochi010EditStrength", section, key("FastEditStrength"), 2, 0, 4);
    else {
        const std::string prefix = method == 2 ? "FastFeedback" : method == 3 ? "FastHybrid" : "FastExtrapolation";
        Float(d, "Fast kuvveti##Mochi010FastPasses", section, key((prefix + "Passes").c_str()), 3, 1, 8);
        Float(d, "İnce ayrıntı##Mochi010FastFine", section, key((prefix + "Fine").c_str()), method == 1 ? 0.f : 1.f, 0, 2);
        Check(d, "Ek haleleri sınırla##Mochi010FastHalo", section, key((prefix + "HaloLimit").c_str()), false);
    }
    ImGui::EndDisabled();
    bool reuse = d.Reuse();
    ImGui::BeginDisabled(!reuse && (d.Placement() != 2 || (d.Fast() && d.Method() == 0)));
    if (ImGui::Checkbox("Frame Reuse##Mochi010FrameReuse", &reuse)) d.Set(section, key("FrameReuse"), reuse ? "1" : "0");
    ImGui::EndDisabled();
    ImGui::TextWrapped("Frame Reuse: Present, geçerli oyun hareketi ve eşlenmiş gecikmeli girdiler gerekir; görüntüyü iki kare geciktirir. Interleaved ile birleşmez. Seçimin açık olması gerekli girdilerin geldiğini göstermez.");
    ImGui::TextWrapped("Interleaved / Feedback / Hybrid hareket geçmişine bağlıdır. Uzamsal sıkıştırma ve giriş eksikliği yöntem kullanılabilirliğini etkiler; ayrıntılı canlı nedenler resmî pencerenin Engine data / Status bölümündedir.");
}
inline void DrawPresent(Draft& d) {
    const auto section = d.Section();
    ImGui::BeginDisabled(d.Wils());
    Enum(d, "Present kodlaması##Mochi010Encoding", section, "NRPresentEncoding", 0, "Auto\0SDR\0HDR10\0scRGB\0", 3);
    Enum(d, "Present hareket / derinlik##Mochi010Guides", section, "NRPresentGuides", 0, "Optional\0Required\0Never\0", 2);
    Enum(d, "İşlenecek Present kareleri##Mochi010PresentFrames", section, "NRPresentFrames", 0, "Her Present\0Oyun karesi başına ilk Present\0", 1);
    Enum(d, "FG çarpanı kaynağı##Mochi010FGSource", section, "NRPresentFgSource", 0, "Auto\0Stable timing\0Legacy timing\0", 2);
    ImGui::EndDisabled();
    if (d.Wils()) ImGui::TextDisabled("Yukarıdaki Present seçenekleri RenoDX işleme katmanına aittir.");
    Choice(d, "HUD koruması##Mochi010HudMode", "HudFix", "Mode", "off", {"off", "auto", "game", "captured"});
    Check(d, "HUD maskesini göster##Mochi010HudMask", "HudFix", "ShowMask", false);
    Enum(d, "Karşılaştırma##Mochi010Compare", "Inspect", "Compare", 0, "Kapalı\0Yan yana\0Bölünmüş görüntü\0", 2);
    Float(d, "Bölme çizgisi##Mochi010Split", "Inspect", "Split", .5f, 0, 1);
    const int inspected = int(d.Number("Inspect", "Layer", 0, 0, 9999));
    const std::string inspection = inspected ? "Layer" + std::to_string(inspected) : "Son görüntü";
    if (ImGui::BeginCombo("İncelenen görüntü##Mochi010InspectLayer", inspection.c_str())) {
        if (ImGui::Selectable("Son görüntü", inspected == 0)) d.Set("Inspect", "Layer", "0");
        if (d.layers.empty()) {
            if (ImGui::Selectable("Layer1 (genel ayarlar)", inspected == 1)) d.Set("Inspect", "Layer", "1");
        } else for (const auto& layer : d.layers) {
            const auto number = std::stoi(layer.substr(5));
            if (ImGui::Selectable(layer.c_str(), inspected == number)) d.Set("Inspect", "Layer", std::to_string(number));
        }
        ImGui::EndCombo();
    }
    ImGui::BeginDisabled(d.Number("Inspect", "Layer", 0, 0, 9999) == 0);
    Enum(d, "Tanılama görüntüsü##Mochi010DebugView", "Inspect", "DebugView", 0, "Kapalı\0Ağ girdisi\0Ağ çıktısı\0Değişim x20\0", 3);
    ImGui::EndDisabled();
    ImGui::TextDisabled("Ağ tanılaması için çalışan bir katman seçin; Son görüntü yalnız karşılaştırma içindir.");
    ImGui::TextWrapped("Preprocess, ekran görüntüsü, kısayollar, tam görüntü ayarları, GPU / bellek raporu ve canlı Engine data: üstteki Resmî pencereyi aç düğmesinde. F5 Lemmylevni işlevinde kalır.");
}
} // namespace OfficialMenu

inline bool OfficialControlsPending() { return OfficialMenu::State().Pending(); }
inline void RefreshOfficialControls() {
    if (!OfficialControlsPending()) { OfficialMenu::State().loaded = false; OfficialMenu::State().checked = -2; }
}
inline void DrawOfficialControls(bool native,const std::string* observation=nullptr) {
    auto& d = OfficialMenu::State();
    if (!d.Pending() && ImGui::GetTime() - d.checked >= 1.0) d.Reload(observation);
    if (!ImGui::CollapsingHeader("Mochi 0.1.0 yenilikleri", ImGuiTreeNodeFlags_DefaultOpen)) return;
    if (!native) ImGui::TextWrapped("Bu denetimler resmî kaynak yoluna aittir. Kullanmak için üstten Resmî oyun kaynağına geç'i seçin; mevcut uyumluluk ayarlarınız korunur.");
    ImGui::TextWrapped("Değişiklikler Uygula ile birlikte kaydedilir. Model / katman değişimi güvenli kaynak boşaltmasını ve yeniden hazırlamayı bekleyebilir.");
    // Tabs stay navigable on compatibility: unavailable settings remain discoverable.
    if (ImGui::BeginTabBar("##Mochi010Tabs")) {
        const auto tab = [&](const char* title, auto draw) {
            if (ImGui::BeginTabItem(title)) {
                ImGui::BeginDisabled(!native || !d.loaded); draw(d); ImGui::EndDisabled();
                ImGui::EndTabItem();
            }
        };
        tab("Ağ ve bellek", OfficialMenu::DrawNetwork);
        tab("Katmanlar", OfficialMenu::DrawLayers);
        tab("Kare işleme", OfficialMenu::DrawFrames);
        tab("Present ve HUD", OfficialMenu::DrawPresent);
        ImGui::EndTabBar();
    }
    ImGui::BeginDisabled(!native || !d.Pending());
    if (ImGui::Button("Uygula##Mochi010ApplyControls")) {
        if (SaveNativeConfig(d.original, d.edited, d.status)) {
            d.original = d.edited; d.status = "Ayarlar kaydedildi; çalışma yolu durumu üstte gösteriliyor.";
        }
    }
    ImGui::EndDisabled(); ImGui::SameLine();
    if (ImGui::Button("Yeniden oku##Mochi010ReloadControls")) d.Reload();
    if (d.Pending()) ImGui::TextDisabled("Kaydedilmemiş değişiklikler var.");
    if (!d.status.empty()) ImGui::TextWrapped("%s", d.status.c_str());
}
} // namespace DlssNr::LemmylevniControls
