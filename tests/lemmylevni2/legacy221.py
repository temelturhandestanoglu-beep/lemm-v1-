"""Check optional legacy entry and fallback on the real startup and route policies."""
from pathlib import Path
import subprocess, tempfile

root = Path(__file__).resolve().parents[2]
op = root/'OptiScaler'
hooks = (op/'hooks/FG_Hooks.cpp').read_text(encoding='utf-8-sig')
init = (op/'dllmain.cpp').read_text(encoding='utf-8-sig')
binding = (op/'dlssnr/AmdMfg22.inl').read_text(encoding='utf-8-sig')
assert 'finalImageFgOutput == FGOutput::AmdMfg' in init
assert hooks.count('!SelectAmdFinal221(pFactory, cq)') == 2
assert 'proc(dll, "LemmyAmdGet221")' in binding and 'proc(dll, "LemmyAmdSet221")' in binding
assert 'state.amdBatch221.store' in binding and 'state.amdSet221.store' in binding
assert binding.index('state.amdSet221.store') < binding.index('state.amdMfgBound22.store(true)')
assert 'activeFgOutput == FGOutput::FSRFG && !State::Instance().amdFinal221' in hooks
assert 'config->DlssNrPresent' not in hooks[hooks.index('static bool SelectAmdFinal221('):hooks.index('HRESULT FGHooks::CreateSwapChain(')]
body = hooks[hooks.index('static bool SelectAmdFinal221('):hooks.index('HRESULT FGHooks::CreateSwapChain(')]
child = (op/'dlssnr/amd/ChildFgSettings.h').read_text()
child = child[child.index('inline void ChildFallback221()'):child.index('// What the running presenter')]
options = (op/'Config.h').read_text(encoding='utf-8-sig')
options = options[options.index('enum HasDefaultValue'):options.index('};',options.index('class CustomOptional'))+2]
parser = (op/'Config.cpp').read_text(encoding='utf-8-sig')
parser = parser[parser.index('if (auto forceXell ='):parser.index('auto ftInput =')]
resolve = init[init.index('// Restore an explicit AMD') if '// Restore an explicit AMD' in init else init.index('const auto finalImageFgOutput'):init.index('const auto finalImageFgOutput')]
cpp = r"""
#include <cassert>
#include <optional>
#include <string>
#include <concepts>
#include <atomic>
#include <cstdio>
#include <thread>
#include "dlssnr/AmdMfgPolicy22.h"
struct IDXGIFactory {};
struct ID3D12CommandQueue {};
enum class FGOutput { NoFG, XeFG, FSRFG, DLSSG, AmdMfg };
enum class API { DX11, DX12, OpenGL, Vulkan };
enum class FGInput { Upscaler, NoFG, ForceXeLL, NvngxFG };
""" + options + r"""
struct Config {
    CustomOptional<enum FGInput> FGInput { FGInput::NoFG };
    CustomOptional<enum FGOutput> FGOutput { FGOutput::NoFG };
    CustomOptional<bool> ForceXeLL {false}, DlssNrPresent {false};
    static Config* Instance() {static Config c;return &c;}
    void parse(std::optional<bool> force){
        auto readBool = [&](auto, auto){return force;};
        """ + parser + r"""
        ForceXeLL.set_from_config(force);
    }
};
static void resolve221(){
""" + resolve + r"""
}
static void verifySelection(){
    auto* c=Config::Instance();
    for(bool finalImage:{false,true})
    for(int choice=0;choice<4;++choice)
    for(auto output:{FGOutput::XeFG,FGOutput::NoFG,FGOutput::FSRFG,FGOutput::DLSSG,FGOutput::AmdMfg})
    for(int mode=0;mode<3;mode++){
        *c=Config{};
        c->DlssNrPresent.set_from_config(finalImage);
        const auto input=choice==0?FGInput::Upscaler:choice==1?FGInput::NvngxFG:FGInput::NoFG;
        std::optional<FGInput> saved;
        if(choice!=3)saved=input;
        c->FGInput.set_from_config(saved); c->FGOutput.set_from_config(output);
        std::optional<bool> force;
        if(mode)force=mode==2;
        c->parse(force);
        resolve221();resolve221();
        const bool overrideXe=mode==2 && output==FGOutput::AmdMfg &&
                              (input==FGInput::Upscaler || (input==FGInput::NoFG && finalImage));
        bool xe = mode==2 && !overrideXe;
        assert(c->FGInput.value_or_default()==(xe?FGInput::ForceXeLL:overrideXe?FGInput::Upscaler:input));
        assert(c->FGOutput.value_or_default()==(xe?FGOutput::XeFG:output));
        assert(c->ForceXeLL.value_or_default()==xe);
        assert(c->FGInput.value_as_chosen()==saved && c->FGOutput.value_as_chosen()==output);
        assert(c->ForceXeLL.value_as_chosen()==force);
    }
    std::puts("PASS 120 ForceXeLL startup profiles, effective route and persistent preferences");
}
enum class SwapchainInteropApi { None, Dx11wDx12 };
struct State {
    API swapchainApi = API::DX11;
    FGInput activeFgInput = FGInput::Upscaler;
    SwapchainInteropApi swapchainInteropApi = SwapchainInteropApi::None;
    std::atomic<bool> amdMfgBound22{false};
    bool currentFeature=false;
    bool amdFinal221 = false;
    std::atomic<bool> amdFallback221{false};
    bool amdMfgRequested22=true;
    bool currentFG=false,currentFGSwapchain=false;
    FGOutput activeFgOutput{};
    static State& Instance(){ static State instance;return instance; }
};
int probes=0, xeload=0;
bool provider=true, xe=true;
namespace LemmyAmd22 {
bool CanStart221(IDXGIFactory*,ID3D12CommandQueue*) { ++probes;return provider; }
}
namespace XeFGProxy { bool InitXeFG(){++xeload;return xe;} }
#define LOG_WARN(...)
#define LOG_INFO(...)
""" + body + child + r"""
int main(){
    verifySelection();
    using namespace LemmyAmd22;
    auto& state=State::Instance();
    for (unsigned round=0;round<4096;round++)
        for(int mask=0;mask<64;mask++){
            state.amdFinal221=bool(mask&1);
            auto initial=state.activeFgOutput=(mask&2)?FGOutput::FSRFG:FGOutput::XeFG;
            state.currentFG=bool(mask&4); state.currentFGSwapchain=bool(mask&8);
            provider=bool(mask&16);xe=bool(mask&32);
            probes=xeload=0;
            state.amdFallback221=false;
            const bool select=(mask&15)==3;
            const bool fallback=select&&!provider;
            auto ok=SelectAmdFinal221(nullptr,nullptr);
            assert(probes==int(select)&&xeload==int(fallback));
            assert(state.amdFallback221==fallback && state.amdMfgRequested22);
            assert(ok==(!fallback || xe));
            assert(state.activeFgOutput==(fallback?(xe?FGOutput::XeFG:FGOutput::NoFG):initial));
        }
    for (unsigned id=0;id<65536;id++) {
        ScopedDx11Bridge scope;
        for(unsigned f=0;f<16;++f) {
            auto vendor=(f&8)?0x1002:0x10de;
            assert(!Eligible(f&1,f&2,f&4,vendor,id));
            bool expected=id>=0x7550 && id<=0x759f && f==15;
            assert(Eligible(f&1,f&2,f&4,vendor,id,true)==expected);
        }
    }
    assert(!creatingDx11Bridge);
    for (int bits=0;bits<1024;bits++){
        state.swapchainApi=static_cast<API>(bits&3);
        state.amdFinal221=bits&4;
        state.activeFgOutput=FGOutput::FSRFG;
        state.currentFG=bits&8; state.currentFGSwapchain=bits&16; state.currentFeature=bits&32;
        state.amdMfgBound22=bool(bits&64);
        state.activeFgInput=(bits&128)?FGInput::NoFG:FGInput::Upscaler;
        state.swapchainInteropApi=(bits&256)?SwapchainInteropApi::Dx11wDx12:SwapchainInteropApi::None;
        if(bits&512)state.activeFgOutput=FGOutput::DLSSG;
        const auto original=state.activeFgOutput;
        state.amdFallback221=false;
        ChildFallback221();
        ChildFallback221();
        const bool fallback=bits==6 || bits==7;
        assert(state.activeFgOutput==(fallback?FGOutput::XeFG:original) && state.amdFallback221==fallback);
    }
    std::puts("PASS 1024 native GL/Vulkan child-window fallback and isolation decisions");
    std::puts("PASS 262144 startup decisions, 1048576 legacy bridge profiles and 1048576 original rejections");
}
"""
with tempfile.TemporaryDirectory() as td:
    exe = Path(td)/'legacy'
    subprocess.run(['g++','-std=c++20','-O2','-no-pie','-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all','-I',str(op),'-x','c++','-','-o',exe],input=cpp,text=True,check=True)
    subprocess.run([exe],check=True)
