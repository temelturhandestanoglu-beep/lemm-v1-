#include <algorithm>
#include <array>
#include <cstring>
#include <cstdint>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <string>
#include <sanitizer/asan_interface.h>
#include <sl_dlss_g.h>
#include <framegen/dlssg/DanielOptionsCache.h>
#define LOG_DEBUG(...) ((void)0)
#define LOG_TRACE(...) ((void)0)
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
using HMODULE = void*;
struct feature_version { unsigned major,minor,patch; auto operator<=>(const feature_version&) const = default; };
enum class FGInput { DLSSG, NoFG, Upscaler };
enum class FGOutput { DLSSG, XeFG };
template<class T> struct Option {
    T fallback {}; std::optional<T> current;
    T value_or_default() const { return current.value_or(fallback); }
    bool has_value() const { return current.has_value(); }
    T value() const { return current.value(); }
    void set_volatile_value(T value) { current=value; }
};
struct Config {
    Option<bool> FGDLSSGOverrideForceDMFG, FGDLSSGAdaMfgUnlock;
    Option<float> FGDLSSGFramerateTargetDMFG;
    Option<unsigned> FGDLSSGOverrideInterpolationCount;
    static Config* Instance() { static Config value; return &value; }
};
struct State {
    FGInput activeFgInput=FGInput::DLSSG; FGOutput activeFgOutput=FGOutput::DLSSG;
    bool dlssgGameDMFGSupported=false;
    feature_version streamlineVersion {2,7,1};
    std::optional<unsigned> dlssgMfgMax;
    sl::DLSSGMode dlssgLastSetMode=sl::DLSSGMode::eOff;
    int dlssgLastSetFrames=0;
    static State& Instance() { static State value; return value; }
};
namespace MfgUnlock {
void TryApply() {}
struct Status { bool ModuleFound=true; };
Status LastStatus() { return {}; }
unsigned UnlockedMax() { return 0; }
}
namespace KernelBaseProxy {
inline HMODULE steam=nullptr;
auto GetModuleHandleA_() { return +[](const char*) -> HMODULE { return steam; }; }
}
namespace Util { HMODULE GetCallerModule(void* caller) { return caller; } }
using PFN_slGetPluginFunction=void*(*)(const char*);
using PFN_slOnPluginLoad=bool(*)();
using PFN_slGetPluginJSONConfig_sl1=const char*(*)();
namespace StreamlineHooks {
inline decltype(&slDLSSGSetOptions) o_slDLSSGSetOptions=nullptr;
inline decltype(&slDLSSGGetState) o_slDLSSGGetState=nullptr;
inline PFN_slOnPluginLoad o_dlssg_slOnPluginLoad=nullptr;
inline PFN_slGetPluginJSONConfig_sl1 o_dlssg_slGetPluginJSONConfig_sl1=nullptr;
inline sl::ViewportHandle lastDlssgViewport {0};
inline sl::DLSSGOptions lastDlssgOptions {};
bool hkdlssg_slOnPluginLoad() { return false; }
const char* hkdlssg_slGetPluginJSONConfig_sl1() { return nullptr; }
bool IsSL1AndDLSSGManaged() { return false; }
sl::Result hkslDLSSGSetOptions(const sl::ViewportHandle&,const sl::DLSSGOptions&);
sl::Result hkslDLSSGGetState(const sl::ViewportHandle& v,sl::DLSSGState& s,const sl::DLSSGOptions* o) {
    return o_slDLSSGGetState ? o_slDLSSGGetState(v,s,o) : sl::Result::eErrorFeatureMissing;
}
void* hkdlssg_slGetPluginFunction(PFN_slGetPluginFunction,const char*,void*);
}
sl::Result StreamlineHooks::hkslDLSSGSetOptions(const sl::ViewportHandle& viewport, const sl::DLSSGOptions& options)
{
    DlssgOptions::MutationClock::Mutation externalMutation;
    if (o_slDLSSGSetOptions == nullptr)
        return sl::Result::eErrorFeatureMissing;

    lastDlssgViewport = viewport;

    // Avoid reading past the game's struct's size
    sl::DLSSGOptions newOptions {};
    auto newStructVer = newOptions.structVersion;

    if (options.structVersion == 1)
        memcpy(&newOptions, &options, 104);
    else if (options.structVersion == 2 || options.structVersion == 3)
        memcpy(&newOptions, &options, 112);
    else if (options.structVersion == 4 || options.structVersion == 5)
        memcpy(&newOptions, &options, 120);
    else
        newOptions = options;

    newOptions.structVersion = newStructVer;

    // Snapshot only the fields available in the game's layout, before our overrides.
    lastDlssgOptions = newOptions;

    auto& state = State::Instance();

    // Disable game's DLSSG when we are trying to create our own instance of DLSSG. Without an FG input there is no
    if (state.activeFgInput != FGInput::DLSSG && state.activeFgInput != FGInput::NoFG &&
        state.activeFgOutput == FGOutput::DLSSG)
    {
        newOptions.mode = sl::DLSSGMode::eOff;
        return o_slDLSSGSetOptions(viewport, newOptions);
    }

    // Make DLSSG auto always mean On
    if (newOptions.mode == sl::DLSSGMode::eAuto)
        newOptions.mode = sl::DLSSGMode::eOn;

    const auto dlssgPotentiallyActive = newOptions.mode == sl::DLSSGMode::eOn ||
                                        newOptions.mode == sl::DLSSGMode::eAuto ||
                                        newOptions.mode == sl::DLSSGMode::eDynamic;

    bool enableDynamicMode = Config::Instance()->FGDLSSGOverrideForceDMFG.value_or_default() &&
                             state.dlssgGameDMFGSupported && dlssgPotentiallyActive;

    if (enableDynamicMode)
    {
        newOptions.mode = sl::DLSSGMode::eDynamic;
    }

    if (newOptions.mode == sl::DLSSGMode::eDynamic && Config::Instance()->FGDLSSGFramerateTargetDMFG.has_value())
    {
        newOptions.dynamicTargetFrameRate = Config::Instance()->FGDLSSGFramerateTargetDMFG.value();
    }

    LOG_TRACE("DLSSG Modified Mode: {}", magic_enum::enum_name(newOptions.mode));

    if (dlssgPotentiallyActive && state.streamlineVersion >= feature_version { 2, 7, 1 })
    {
        // Before the read, so the count this captures is the patched one. Five stays under the
        // sanity bound below.
        MfgUnlock::TryApply();

        // nvngx_dlssg.dll can load after this runs, and the ceiling read before it does is Ada's
        // 1. Caching that holds it for the session and clamps the override to it. ModuleFound
        // means the patches have been attempted, so from there the answer is final either way.
        const bool unlockPending =
            Config::Instance()->FGDLSSGAdaMfgUnlock.value_or_default() && !MfgUnlock::LastStatus().ModuleFound;

        // Populate dlssgMfgMax once
        if (!state.dlssgMfgMax.has_value() && !unlockPending)
        {
            sl::DLSSGState localState {};
            sl::DLSSGOptions localOptions {};
            if (o_slDLSSGGetState != nullptr &&
                o_slDLSSGGetState(viewport, localState, &localOptions) == sl::Result::eOk)
            {
                // A wrapper ahead of the snippet can answer a lower ceiling than the patched one.
                if (auto unlockedMax = MfgUnlock::UnlockedMax(); unlockedMax > localState.numFramesToGenerateMax)
                    localState.numFramesToGenerateMax = unlockedMax;

                if (localState.numFramesToGenerateMax > 0 && localState.numFramesToGenerateMax < 6)
                {
                    state.dlssgMfgMax = localState.numFramesToGenerateMax;
                    LOG_TRACE("Saving original numFramesToGenerateMax: {}", state.dlssgMfgMax.value());

                    // Volatile: the clamp holds for this run and leaves the ini setting alone.
                    if (Config::Instance()->FGDLSSGOverrideInterpolationCount.has_value() &&
                        Config::Instance()->FGDLSSGOverrideInterpolationCount.value() > state.dlssgMfgMax.value())
                    {
                        Config::Instance()->FGDLSSGOverrideInterpolationCount.set_volatile_value(
                            state.dlssgMfgMax.value());
                    }
                }
            }
        }

        // Won't take effect with Dynamic
        if (Config::Instance()->FGDLSSGOverrideInterpolationCount.has_value())
        {
            auto overrideCount = Config::Instance()->FGDLSSGOverrideInterpolationCount.value();
            if (overrideCount != 0)
                newOptions.numFramesToGenerate = overrideCount;
            else if (!enableDynamicMode)
                newOptions.mode = sl::DLSSGMode::eOff;
        }
    }
    else if (dlssgPotentiallyActive && Config::Instance()->FGDLSSGOverrideInterpolationCount.has_value() &&
             Config::Instance()->FGDLSSGOverrideInterpolationCount.value() != 0)
    {
        // Once. slDLSSGSetOptions runs per frame.
        static bool warnedNoMfg = false;

        if (!warnedNoMfg)
        {
            warnedNoMfg = true;
            LOG_WARN("Interpolation count override ignored: Streamline {}.{}.{}, multi frame generation "
                     "needs 2.7.1",
                     state.streamlineVersion.major, state.streamlineVersion.minor, state.streamlineVersion.patch);
        }
    }

    state.dlssgLastSetMode = newOptions.mode;
    state.dlssgLastSetFrames = newOptions.mode == sl::DLSSGMode::eOff ? 0 : (int) newOptions.numFramesToGenerate;

    const auto result = o_slDLSSGSetOptions(viewport, newOptions);
    static thread_local int loggedMode = -1;
    static thread_local uint32_t loggedCount = ~0u;
    if (loggedMode != static_cast<int>(newOptions.mode) || loggedCount != newOptions.numFramesToGenerate ||
        result != sl::Result::eOk)
    {
        LOG_INFO("DLSSG options: requested={} forwarded={} generatedFrames={} result={}",
                 static_cast<int>(options.mode), static_cast<int>(newOptions.mode), newOptions.numFramesToGenerate,
                 static_cast<int>(result));
        loggedMode = static_cast<int>(newOptions.mode);
        loggedCount = newOptions.numFramesToGenerate;
    }
    return result;
}
void* StreamlineHooks::hkdlssg_slGetPluginFunction(PFN_slGetPluginFunction original, const char* functionName,
                                                   void* caller)
{
    LOG_DEBUG("{}", functionName);

    if (strcmp(functionName, "slOnPluginLoad") == 0)
    {
        o_dlssg_slOnPluginLoad = (PFN_slOnPluginLoad) original(functionName);
        return reinterpret_cast<void*>(&hkdlssg_slOnPluginLoad);
    }

    if (strcmp(functionName, "slDLSSGSetOptions") == 0)
    {
        o_slDLSSGSetOptions = (decltype(&slDLSSGSetOptions)) original(functionName);
        // An OTA plugin can supersede the one that supplied the cached pair.
        o_slDLSSGGetState = (decltype(&slDLSSGGetState)) original("slDLSSGGetState");

        // Give steam overlay the original as it seems to be hooking it
        auto steamOverlay = KernelBaseProxy::GetModuleHandleA_()("gameoverlayrenderer64.dll");
        if (steamOverlay != nullptr)
        {
            if (HMODULE callerModule = Util::GetCallerModule(caller); callerModule == steamOverlay)
                return reinterpret_cast<void*>(o_slDLSSGSetOptions);
        }

        return reinterpret_cast<void*>(&hkslDLSSGSetOptions);
    }

    if (strcmp(functionName, "slDLSSGGetState") == 0)
    {
        o_slDLSSGGetState = (decltype(&slDLSSGGetState)) original(functionName);
        o_slDLSSGSetOptions = (decltype(&slDLSSGSetOptions)) original("slDLSSGSetOptions");

        // Give steam overlay the original as it seems to be hooking it
        auto steamOverlay = KernelBaseProxy::GetModuleHandleA_()("gameoverlayrenderer64.dll");
        if (steamOverlay != nullptr)
        {
            if (HMODULE callerModule = Util::GetCallerModule(caller); callerModule == steamOverlay)
                return reinterpret_cast<void*>(o_slDLSSGGetState);
        }

        return reinterpret_cast<void*>(&hkslDLSSGGetState);
    }

    if (strcmp(functionName, "slGetPluginJSONConfig") == 0 && IsSL1AndDLSSGManaged())
    {
        o_dlssg_slGetPluginJSONConfig_sl1 = reinterpret_cast<PFN_slGetPluginJSONConfig_sl1>(original(functionName));

        if (o_dlssg_slGetPluginJSONConfig_sl1 != nullptr)
        {
            LOG_WARN("Hooking SL1 DLSSG slGetPluginJSONConfig");
            return reinterpret_cast<void*>(&hkdlssg_slGetPluginJSONConfig_sl1);
        }
    }

    // Ensure that we have those DLSSG calls
    if (!o_slDLSSGSetOptions)
        o_slDLSSGSetOptions = (decltype(&slDLSSGSetOptions)) original("slDLSSGSetOptions");

    if (!o_slDLSSGGetState)
        o_slDLSSGGetState = (decltype(&slDLSSGGetState)) original("slDLSSGGetState");

    return original(functionName);
}
static void Check(bool ok,const char* why) { if(!ok) throw std::runtime_error(why); }
static sl::DLSSGOptions forwarded;
static unsigned forwardedViewport=0, setterId=0, getterId=0;
static bool failSet=false,failGet=false,omitSet=false,omitGet=false;
static sl::Result Set(unsigned id,const sl::ViewportHandle& v,const sl::DLSSGOptions& o) {
    setterId=id; forwardedViewport=static_cast<unsigned>(v); forwarded=o;
    return failSet ? sl::Result::eErrorInvalidParameter : sl::Result::eOk;
}
static sl::Result Get(unsigned id,sl::DLSSGState& s) {
    getterId=id; s.numFramesToGenerateMax=id==1?2:5;
    return failGet ? sl::Result::eErrorInvalidParameter : sl::Result::eOk;
}
static sl::Result SetA(const sl::ViewportHandle& v,const sl::DLSSGOptions& o) { return Set(1,v,o); }
static sl::Result SetB(const sl::ViewportHandle& v,const sl::DLSSGOptions& o) { return Set(2,v,o); }
static sl::Result GetA(const sl::ViewportHandle&,sl::DLSSGState& s,const sl::DLSSGOptions*) { return Get(1,s); }
static sl::Result GetB(const sl::ViewportHandle&,sl::DLSSGState& s,const sl::DLSSGOptions*) { return Get(2,s); }
static void* ResolveB(const char* name) {
    if(!std::strcmp(name,"slDLSSGSetOptions")) return omitSet?nullptr:reinterpret_cast<void*>(&SetB);
    if(!std::strcmp(name,"slDLSSGGetState")) return omitGet?nullptr:reinterpret_cast<void*>(&GetB);
    return reinterpret_cast<void*>(0x1230);
}
static void Run(const std::string& name) {
    using namespace StreamlineHooks;
    o_slDLSSGSetOptions=&SetA; o_slDLSSGGetState=&GetA;
    sl::ViewportHandle view {7}; sl::DLSSGOptions options {};
    options.mode=sl::DLSSGMode::eAuto; options.numFramesToGenerate=3; options.colorWidth=1920;
    if(name.size()==2 && name[0]=='v') {
        const unsigned version=unsigned(name[1]-'0'); options.structVersion=version;
        // The actual SDK object/layout is used; poison the bytes that an older
        // game's allocation does not contain. The consumer may read its prefix.
        const size_t length=version==1?104:version<=3?112:120;
        Check(sizeof(options)==120,"fixture must use the real 120-byte current SDK layout");
        __asan_poison_memory_region(reinterpret_cast<char*>(&options)+length,sizeof(options)-length);
        const auto result=hkslDLSSGSetOptions(view,options);
        __asan_unpoison_memory_region(&options,sizeof(options));
        Check(result==sl::Result::eOk,"old version rejected");
        Check(lastDlssgOptions.structVersion==5,"cached options not normalized to available layout");
        Check(lastDlssgOptions.mode==sl::DLSSGMode::eAuto && lastDlssgOptions.colorWidth==1920,"game snapshot changed");
        Check(forwarded.mode==sl::DLSSGMode::eOn && forwardedViewport==7,"forwarded options or viewport lost");
        Check(forwarded.dynamicTargetFrameRate==0,"absent appended field did not keep its default");
    } else if(name=="snapshot-before-override") {
        Config::Instance()->FGDLSSGOverrideInterpolationCount.current=1;
        Check(hkslDLSSGSetOptions(view,options)==sl::Result::eOk,"set failed");
        Check(lastDlssgOptions.mode==sl::DLSSGMode::eAuto && lastDlssgOptions.numFramesToGenerate==3,"snapshot contains host override");
        Check(forwarded.mode==sl::DLSSGMode::eOn && forwarded.numFramesToGenerate==1,"host override lost");
    } else if(name=="setter-switch" || name=="getter-switch" || name=="switch-missing-getter" || name=="switch-missing-setter") {
        omitGet=name=="switch-missing-getter"; omitSet=name=="switch-missing-setter";
        const bool askGetter=name=="getter-switch" || omitSet;
        hkdlssg_slGetPluginFunction(&ResolveB,askGetter?"slDLSSGGetState":"slDLSSGSetOptions",nullptr);
        const auto result=hkslDLSSGSetOptions(view,options);
        if(omitSet) {
            Check(result==sl::Result::eErrorFeatureMissing && setterId==0,"missing active setter reused old provider");
        } else {
            Check(result==sl::Result::eOk && setterId==2,"setter retained superseded provider");
            Check(getterId==(omitGet?0u:2u),"query came from a different provider than its setter");
            Check(omitGet ? !State::Instance().dlssgMfgMax.has_value() : State::Instance().dlssgMfgMax==5,
                  "max-count evidence retained the wrong plugin");
        }
    } else if(name=="missing-getter") {
        o_slDLSSGGetState=nullptr;
        Check(hkslDLSSGSetOptions(view,options)==sl::Result::eOk,"valid setter rejected without optional getter");
        Check(setterId==1 && !State::Instance().dlssgMfgMax,"missing query fabricated max-count evidence");
    } else if(name=="get-failure") {
        failGet=true;
        Check(hkslDLSSGSetOptions(view,options)==sl::Result::eOk,"query failure blocked setter");
        Check(!State::Instance().dlssgMfgMax,"failed query cached max count");
    } else if(name=="set-failure") {
        failSet=true;
        Check(hkslDLSSGSetOptions(view,options)==sl::Result::eErrorInvalidParameter,"SDK setter failure hidden");
    } else if(name=="missing-setter") {
        o_slDLSSGSetOptions=nullptr;
        Check(hkslDLSSGSetOptions(view,options)==sl::Result::eErrorFeatureMissing && getterId==0,"missing setter not rejected");
    } else if(name=="steam-original") {
        KernelBaseProxy::steam=reinterpret_cast<void*>(0x1000);
        auto entry=hkdlssg_slGetPluginFunction(&ResolveB,"slDLSSGSetOptions",KernelBaseProxy::steam);
        auto setter=reinterpret_cast<decltype(&slDLSSGSetOptions)>(entry);
        Check(setter(view,options)==sl::Result::eOk && forwarded.mode==sl::DLSSGMode::eAuto,"Steam original path changed");
    } else if(name=="unknown-export") {
        Check(hkdlssg_slGetPluginFunction(&ResolveB,"unrelated",nullptr)==reinterpret_cast<void*>(0x1230),"unrelated export changed");
    } else throw std::runtime_error("unknown test");
}
int main(int argc,char** argv) {
    try { Check(argc==2,"case required"); Run(argv[1]); std::cout<<"PASS "<<argv[1]<<'\n'; }
    catch(const std::exception& error) { std::cerr<<error.what()<<'\n'; return 1; }
}
