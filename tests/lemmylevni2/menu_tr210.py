"""Check Turkish macro-generated menu text and run the real lookup/format code without Win32 or a GPU."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from run import CXX, cut

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'tools/i18n'))
import i18n

main = i18n.read_table('tr')
extra = i18n.read_table('tr_runtime')
src = (root / 'OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc').read_text(encoding='utf-8')
reno = {key for key, _, stack in i18n.literals(src) if key and any(s.startswith('MZR_') for s in stack)}
assert len(reno) == 169 and "Engine skin structure" in reno
assert not any(word in src for word in ("MochizukiRenoFastSade", "Shared Fast 2 Pass", "Plain version"))
assert not any(word in key or word in value for key, value in {**main, **extra}.items()
               for word in ("Sade V", "Ortak Hızlı", "Shared Fast 2 Pass", "Plain V", "Hızlı 2 Geçiş"))
assert 'Pass strength' in reno
assert '2.00 keeps the original Sade look. Lower values soften the second stage. Higher values add a limited boost without a third model run.' in reno
missing = sorted(reno - main.keys() - extra.keys())
assert not missing, f'{len(missing)} missing RenoDX strings, e.g. {missing[:4]}'
assert not set(main).intersection(extra)
ghost_help = next(main[key] for key in main if key.startswith("Only works while Silver Optimized is running."))
assert all(term in ghost_help for term in ("güncel hareket", "gerçek derinlik", "Boiling Filter", "NR etkisi"))
jitter=next(key for key in main if key.startswith("With an upscaler the frame NR sees"))
assert all(t in jitter and t in main[jitter] for t in ("RG16F","RG32F"))
for key, text in {**main, **extra}.items():
    assert text.strip() and not i18n.problems(key, text), (key, text, i18n.problems(key, text))
for key in reno | {'Upscaler', 'Paper white', 'Floor Filter', 'Frame Reuse mode', 'Preset', 'ON', 'OFF',
                   'Running.%s', 'Search...', 'Stabilizer', 'DLSS NR : OFF', 'Foveated NR (experimental)'}:
    assert {**main, **extra}[key] != key, key

# 2.1.19: the section headings. ScopedCollapsingHeader is in menu_common.h, read before MenuLocaleImGui.h shadows ImGui, and
# showed them in English (the owner's photo of 24 December 2026). It translates its own label.
common = (root / 'OptiScaler/menu/menu_common.h').read_text(encoding='utf-8')
assert 'ImGui::CollapsingHeader(MenuLocale::Label(label), flags)' in common
titles = {title.split('##')[0] for file in ('menu/menu_common.cpp', 'dlssnr/DlssNr_Menu.cpp')
          for title in re.findall(r'ScopedCollapsingHeader\("([^"]+)"', (root / 'OptiScaler' / file).read_text(encoding='utf-8'))}
names = {'OpenRR', 'OpenSR', 'FSR-RR'}   # products: the same in every language
assert len(titles) > 20 and not titles - names - main.keys() - extra.keys(), titles - names - main.keys() - extra.keys()

cpp = (i18n.I18N / 'MenuLocale.cpp').read_text(encoding='utf-8')
# Same production lookup/validation. Only Win32 fonts, other locales and the hash-map dependency are omitted.
program = r'''
#include <atomic>
#include <cassert>
#include <cstdarg>
#include <cstring>
#include <deque>
#include <iostream>
#include <memory>
#include <mutex>
#include <string>
#include <unordered_map>
#include <vector>
#include <strings.h>
#include "MenuLocale.h"
#define _strnicmp strncasecmp
namespace MenuLocale {
namespace Tables {
struct Entry { const char *key; const char *text; };
static constexpr const char* keys[] = {
#include "keys.inl"
};
static constexpr Entry turkish[] = {
#include "tr.inl"
};
bool Has(const char* code) { return std::strcmp(code,"tr") == 0; }
size_t KeyCount() { return std::size(keys); }
const char* Key(size_t i) { return keys[i]; }
const Entry* Find(const char* code, size_t& count) {
    if (std::strcmp(code,"tr") != 0) return nullptr;
    count=std::size(turkish);
    return turkish;
}
}
''' + cut(cpp, 'bool TranslationIsSafe(', 'int LanguageCount()') + r'''
'''  # The format scanner comes before TranslationIsSafe in the production source.
scanner = cut(cpp, 'template <typename Out>', 'struct Item')
program = program.replace('bool TranslationIsSafe(', scanner + 'bool TranslationIsSafe(', 1)
program += cut(cpp, 'struct Item', 'std::string FontsFolder()').replace(
    'ankerl::unordered_dense::map', 'std::unordered_map')
program += cut(cpp, 'enum class Script', 'struct FontFile')
program += cut(cpp, 'const LanguageRow* FindRow(', '} // namespace')
program += cut(cpp, 'const char* MatchLanguage(', 'const char* DetectSystemLanguage()')
program += r"""
const char* DetectSystemLanguage() { return "tr"; }
bool EnsureFonts(ImFontAtlas*, const LanguageRow&) { return true; }
"""
program += cut(cpp, 'void Request(', 'const char* ActiveCode()')
program += cut(cpp, 'const char* ActiveCode()', '} // namespace MenuLocale')
# Real XeFG visibility gates, option and controls. The SDK reports the current
# session independently of edits intended for the next initialization.
menu = (root / 'OptiScaler/menu/menu_common.cpp').read_text(encoding='utf-8')
guard = cut(menu, 'if (ScopedCard::Shows("fg_xefg")', 'ScopedCard card { "XeFG Settings"')
scene = cut(menu, 'if (!basic && !XeFGInputs::Passthrough())', 'if (config->IsFGEnabled() && FGHooks::RtssLoaded())')
assert guard and scene and menu.index(guard) < menu.index(scene) < menu.index('ScopedCollapsingHeader("Extended XeFG')
assert menu.count('config->XeFGSceneChangeThreshold') == 1 and 'SetSceneChangeThreshold(' not in menu
option = cut((root / 'OptiScaler/Config.h').read_text(encoding='utf-8'), 'enum HasDefaultValue', 'constexpr inline int UnboundKey')
program += r'''
}
#include <framegen/xefg/XeFG_SceneThreshold.h>
#include <limits>
#include <optional>
''' + option + r'''
namespace SceneTest {
struct Config { CustomOptional<float, NoDefault> XeFGSceneChangeThreshold; } settings;
enum class FGInput { NoFG, ForceXeLL, Upscaler };
enum class FGOutput { FSRFG, XeFG };
struct {
    FGInput activeFgInput = FGInput::Upscaler;
    FGOutput activeFgOutput = FGOutput::XeFG;
    void* currentFGSwapchain = &settings;
} state;
namespace ScopedCard { bool Shows(const char* name) {return std::string_view(name)=="fg_xefg";} }
namespace XeFGProxy { void* Module() {return &state;} }
namespace XeFGInputs { bool passthrough=false; bool Passthrough() {return passthrough;} }
std::string note, status, help;
int choice = -1, shown = -1;
bool slider = false;
std::optional<float> edit;
constexpr int ImGuiSliderFlags_AlwaysClamp = 1;
#define IM_ARRAYSIZE(x) std::size(x)
void ShowHelpMarker(const char* tip) {help=MenuLocale::Text(tip);}
int StatusWarn() {return 1;}
namespace ImGui {
    void SetNextItemWidth(float w) {assert(w>0);}
    bool Combo(const char* label,int* mode,const char* const items[],int count) {
        assert(std::string_view(MenuLocale::Label(label))=="Sahne değişimi algılama###Scene change detection##xefg");
        assert(count==2 && std::string_view(MenuLocale::Text(items[0]))=="Otomatik");
        assert(std::string_view(MenuLocale::Text(items[1]))=="Elle");
        shown=*mode;
        if(choice==-1) return false;
        *mode=choice;
        return true;
    }
    bool SliderFloat(const char* label,float* x,float lo,float hi,const char*,int flags) {
        assert(std::string_view(MenuLocale::Label(label))=="Duyarlılık###Sensitivity##xefgScene");
        assert(lo==0 && hi==1 && flags==ImGuiSliderFlags_AlwaysClamp);
        assert(*x==settings.XeFGSceneChangeThreshold.value());
        slider=true;
        if(!edit) return false;
        *x=*edit;
        return true;
    }
    void TextDisabled(const char* fmt) {
        (note.empty()?note:status)=MenuLocale::Text(fmt);
    }
    void TextDisabled(const char* fmt,float value) {status=MenuLocale::Printf(fmt,value);}
    void TextColored(int color,const char* text) {assert(color==StatusWarn());status=MenuLocale::Text(text);}
}
void Draw(bool basic=false, bool fgOutput=true) {
    Config* config=&settings;
    constexpr float menuResScale=1;
    shown=-1; slider=false;
    note.clear(); status.clear(); help.clear();
''' + guard + scene + r'''
    }
}
void Check() {
    auto& pref=settings.XeFGSceneChangeThreshold;
    choice=1;
    Draw(true); assert(shown==-1);
    Draw(false,false); assert(shown==-1);
    for(auto input:{FGInput::NoFG,FGInput::ForceXeLL}) {
        state.activeFgInput=input; Draw(); assert(shown==-1);
    }
    state.activeFgInput=FGInput::Upscaler;
    state.activeFgOutput=FGOutput::FSRFG; Draw(); assert(shown==-1);
    state.activeFgOutput=FGOutput::XeFG;
    state.currentFGSwapchain=nullptr; Draw(); assert(shown==-1);
    state.currentFGSwapchain=&settings;
    XeFGInputs::passthrough=true; Draw(); assert(shown==-1 && !pref);
    XeFGInputs::passthrough=false;
    choice=-1; Draw();
    assert(shown==0 && !slider && !pref.value_for_config());
    assert(note.find("yeniden başlatıldığında")!=note.npos && status.find("uygulanmıyor")!=status.npos);
    assert(help.find("0,70")!=help.npos && help.find("ara kare üretimini daha sık atlayabilir")!=help.npos);
    choice=1; Draw(); assert(slider && pref.value_for_config()==0.7f);
    choice=-1;
    for(float value:{0.f,0.5f,1.f}) {edit=value; Draw(); assert(shown==1 && pref==value);}
    for(float value:{-0.01f,1.01f,std::numeric_limits<float>::quiet_NaN(),std::numeric_limits<float>::infinity()}) {
        edit=value; Draw(); assert(pref==1.f);
    }
    edit=0.3f;
    XeFGScene::Publish({XeFGScene::Status::Applied,0.9f}); Draw();
    assert(pref==0.3f && status=="Geçerli sahne duyarlılığı 0.9");
    edit.reset();
    XeFGScene::Publish({XeFGScene::Status::Unsupported,0.9f}); Draw();
    assert(status.find("desteklemiyor")!=status.npos && pref==0.3f);
    XeFGScene::Publish({XeFGScene::Status::Rejected,0.9f}); Draw();
    assert(status.find("kabul etmedi")!=status.npos && pref==0.3f);
    XeFGScene::Publish({XeFGScene::Status::Applied,0.9f});
    choice=0; Draw(true); assert(shown==-1 && pref==0.3f);
    Draw(); assert(!slider && !pref.value_for_config() && status=="Geçerli sahne duyarlılığı 0.9");
    std::cout<<"PASS advanced XeFG scene control, visibility, automatic, manual, next session and Turkish feedback\n";
}
}
int main() {
    using namespace MenuLocale;
    const auto select = [](const char* language) {
        Request(language);
        ApplyPending(nullptr);
        return active.load();
    };
    const auto* en = select("en");
    const auto* tr = select("tr");
    SceneTest::Check();
    const char* original = Label("Halo protection");
    for (int i = 0; i < 128; ++i) {
        assert(select(("unknown-" + std::to_string(i)).c_str()) == en);
        assert(select(i % 2 ? "auto" : "tr-TR") == tr);
        assert(Label("Halo protection") == original);
        assert(std::string(Text("Frame Reuse mode")) != "Frame Reuse mode");
    }
    const auto check = [](const auto& entries) {
        for (const auto& [key, translated] : entries) {
            assert(TranslationIsSafe(key, translated));
            assert(std::string(Text(key)) == translated);
            assert(std::string(Label(key)) == std::string(translated) + "###" + key);
        }
    };
    constexpr Tables::Entry extra[] = {
#include "tr_runtime.inl"
    };
    check(Tables::turkish);
    check(extra);
    assert(std::string(Text("Passes mode")) == "Geçiş modu");
    assert(std::string(Text("Real passes")) == "Gerçek geçişler");
    assert(std::string(Text("Sade")) == "Sade");
    assert(std::string(Text("Boiling Filter")) == "Titreşim filtresi (Boiling Filter)");
    assert(std::string(Text("Reduce motion trails (#503)")) == "Hareket izi azaltma (#503)");
    assert(std::string(Text("Feedback")) == "Geri besleme");
    assert(std::string(Text("Hybrid")) == "Karma");
    assert(std::string(Text("Look contribution")) == "Görünüm katkısı");
    assert(std::string(Text("Single-pass effect")) == "Tek geçiş etkisi");
    assert(std::string(Text("Sade strength")) == "Sade gücü");
    assert(std::string(Text("Extrapolation strength")) == "Ekstrapolasyon gücü");
    assert(std::string(Text("Network intensity")) == "Ağ yoğunluğu");
    assert(std::string(Text("Both sides + bright fallback")) == "Çift taraflı + gerektiğinde Parlak");
    assert(std::string(Text("Edit strength")) == "Düzenleme gücü");
    assert(std::string(Text("Interleaved")) == "Dönüşümlü");
    assert(std::string(Text("Fast extrapolation")) == "Ekstrapolasyon");
    assert(std::string(Text("Last NR path: Sade")) == "Son NR işleminde Sade kullanıldı.");
    assert(std::string(Label("Pass strength")) == "Geçiş gücü###Pass strength");
    assert(std::string(Label("Shadows##x")) == "Gölgeler###Shadows##x");
    assert(std::string(Label("Shadows###x")) == "Gölgeler###x");
    assert(std::string(Label("##internal")) == "##internal");
    assert(std::string(Format("FSR %s##%d")) == "FSR %s##%d");
    assert(Printf("Running.%s", "") == "Çalışıyor.");
    assert(std::string(Text("MochizukiRenoIntensity")) == "MochizukiRenoIntensity");
    const std::string status = "NR without upscaling (F5 motion, synthetic depth, scene reset, stabilized): mochizuki: running";
    const std::string stats = "mochizuki 1708x960 (model 1708x960, 2 passes) (dynamic resolution, frame 1705x960), network 4.06 ms (p95 4.18), 46750 frames";
    assert(StatusText(status) == "Yükseltmesiz NR (F5 hareketi, yapay derinlik, sahne sıfırlandı, sabitlenmiş): mochizuki: çalışıyor");
    assert(StatusText(stats) == "mochizuki 1708x960 (model 1708x960, 2 geçiş) (dinamik çözünürlük, kare 1705x960), ağ 4.06 ms (p95 4.18), 46750 kare");
    assert(StatusText("running at 1920x1080, preset A") == "çalışıyor, 1920x1080, ön ayar A");
    assert(StatusText("mochizuki: unknown error 0x21") == "mochizuki: unknown error 0x21");
    assert(StatusText("D:/games/%s/frames") == "D:/games/%s/frames");
    const std::string stall = "Turned off: the GPU held one NR job for 3.2 s";
    const std::string warning = ", the warning before a freeze that can lock the PC. Turn NR on again to retry. "
                                "AmdStallStandDownMs=0 turns this check off.";
    const auto shortNote = StatusText(stall + warning);
    assert(shortNote.starts_with("NR kapatıldı.") && shortNote.find("3.2 s.") != std::string::npos);
    assert(shortNote.find("AmdStallStandDownMs=0") != std::string::npos);
    const auto over = StatusText(stall + "; VRAM was over budget (15.4/14.9 GB)" + warning);
    assert(over.find("3.2 s. Ekran belleği sınırı aşıldı (15.4/14.9 GB).") != std::string::npos);
    assert(StatusText(stall) == stall);
    active = en;
    assert(StatusText(stall + warning) == stall + warning);
    assert(StatusText(stats) == stats && StatusText(status) == status);
    assert(std::string(Text("Shadows")) == "Shadows");
    assert(std::string(Label("Shadows##x")) == "Shadows###Shadows##x");
    active = nullptr;
    std::cout << "PASS " << std::size(Tables::turkish) << " base and " << std::size(extra)
              << " extra Turkish display strings, IDs, formats, runtime statuses and 256 language switches\n";
}
'''
with tempfile.TemporaryDirectory() as d:
    base = Path(d)
    path = base / 'menu.cpp'
    path.write_text(program, encoding='utf-8')
    exe = base / 'menu'
    subprocess.run([*CXX, '-no-pie', '-Werror', '-I', str(i18n.I18N), '-I', str(root/'OptiScaler'), str(path), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
print(f'PASS {len(reno)} unique RenoDX macro labels and help strings')
