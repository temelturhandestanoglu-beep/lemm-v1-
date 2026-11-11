#include <atomic>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <memory>
#include <mutex>
#include <cassert>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>
#include <iostream>
#include "LegacyFrameClock.h"

#define LOG_TRACE(...) ((void)0)
#define LOG_TRACE_LOWLATENCY(...) ((void)0)
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)

enum class LowLatencyInput { None, Auto, Reflex, XeLL, AntiLag2, UeLowLatency, OptiScaler, _ };
enum class LowLatencyMode { None, Auto, Reflex, XeLL, AntiLag2 };
enum class ForceReflex { Auto, ForceDisable };
enum class FGInput { Upscaler, XeFG, Other };
enum class FGOutput { XeFG, FSRFG, Other };
enum class API { NotSelected, DX12 };
enum class InputMarkerMode { FullMarkers, SimStartOnly };
enum class MarkerType { SIMULATION_START, SIMULATION_END, RENDERSUBMIT_START, RENDERSUBMIT_END,
                        PRESENT_START, PRESENT_END, OUT_OF_BAND_PRESENT_START };
struct InputContext { LowLatencyInput caller; bool localContext=false, noFrameId=false;
                      InputMarkerMode markerMode; API api; };
enum class InputResult { Ok, UsingDifferentInput, InputNotSupported, LowLatencyUpdateFail, NoReadyOutput, GenericError };
struct MarkerParams { uint32_t frame_id; MarkerType marker_type; std::optional<bool> interpolated={}; };
struct SleepMode { bool low_latency_enabled=false, use_markers_to_optimize=false, use_min_queue_time=false;
                   uint32_t minimum_interval_us=0; };
struct IUnknown { virtual ~IUnknown()=default; };
struct ID3D12Device: IUnknown {};
struct ID3D12CommandQueue: IUnknown {};
using DWORD=unsigned;
static DWORD sourceThread=101;
static DWORD GetCurrentThreadId(){return sourceThread;}
namespace Microsoft::WRL { template<class T> struct ComPtr {
 T* p=nullptr; T* Get()const{return p;} void Reset(){p=nullptr;}
 ComPtr& operator=(T* v){p=v;return *this;}
}; }
template<class T> struct Setting { T value{}; T value_or_default()const{return value;}
 void set_volatile_value(T next){value=next;} };
struct Config {
 Setting<::LowLatencyInput> LowLatencyInput{::LowLatencyInput::Auto};
 Setting<bool> LegacyLowLatency{true}, DlssNrPresent{true}, FGEnabled{true};
 Setting<ForceReflex> FN_ForceReflex{ForceReflex::Auto};
 static Config* Instance(){static Config c;return &c;}
};
struct IFGFeature {
 LegacyLatency::FrameIds<3> ids;
 uint32_t ReserveLatencyFrameId(){return ids.ReserveNative(1);}
};
struct State {
 void* currentFeature=nullptr; IFGFeature* currentFG=nullptr; bool isShuttingDown=false;
 FGInput activeFgInput=FGInput::Upscaler; FGOutput activeFgOutput=FGOutput::XeFG;
 uint32_t reflexFrameId=0;
 static State& Instance(){static State s;return s;}
};
namespace InputOwnership { inline bool native=true; bool NativeFfxFG(){return native;} }
namespace InputXeLL { bool IsNative(){return false;} }
template<class T> struct flag_set {
 std::array<bool,static_cast<size_t>(T::_)> values{};
 bool operator[](T v)const{return values[static_cast<size_t>(v)];}
 void set(T v){values[static_cast<size_t>(v)]=true;}
 size_t count()const{size_t n=0;for(bool b:values)n+=b;return n;}
};
struct FrameReport { uint64_t frameID; };
// The historical fixture exercises the unchanged non-TV path. Scoped cadence calls
// have their own actual-body fixtures; reaching these disabled-path doubles is an error.
namespace TvCadence { enum class Quality { Missing, Approximate, SdkAccepted }; }
static struct {bool scoped=false;std::mutex mutex;uint64_t epoch=1;} tv;
struct LowLatencyTech {
 LowLatencyMode get_mode(){return LowLatencyMode::XeLL;}
 SleepMode mode{}; std::vector<SleepMode> modes; std::vector<uint32_t> slept;
 std::vector<MarkerParams> markers;
 void set_sleep_mode(SleepMode* p){mode=*p;modes.push_back(*p);}
 void sleep(std::optional<uint32_t> id){slept.push_back(id.value_or(0));}
 void set_marker(IUnknown*,MarkerParams p){markers.push_back(p);}
 void set_async_marker(ID3D12CommandQueue*,MarkerParams p){markers.push_back(p);}
};
struct XeLL:LowLatencyTech {
 struct CheckedResult {bool accepted() const {assert(false);return false;}};
 CheckedResult TryMarker(IUnknown*,const MarkerParams&){assert(false);return {};}
 TvCadence::Quality CheckedQuality(uint32_t){assert(false);return TvCadence::Quality::Missing;}
};
static bool marker_supported(InputMarkerMode,MarkerType){return true;}
class InputCommon {
 public:
 inline static flag_set<LowLatencyInput> avaliableInputs{};
 inline static LowLatencyInput activeInput=LowLatencyInput::None;
 inline static LowLatencyMode activeOutput=LowLatencyMode::XeLL;
 inline static std::array<std::atomic<API>,static_cast<size_t>(LowLatencyInput::_)> input_api{};
 inline static std::atomic<API> output_api=API::DX12;
 inline static std::atomic_bool legacy_input_running=false;
 inline static std::atomic_bool external_frame_id_owner=false;
 inline static SleepMode legacy_sleep_mode{};
 inline static std::array<SleepMode,static_cast<size_t>(LowLatencyInput::_)> sleep_mode_copies{};
 inline static std::atomic<std::shared_ptr<LowLatencyTech>> currently_active_tech{std::make_shared<LowLatencyTech>()};
 inline static std::atomic<std::shared_ptr<LowLatencyTech>> xefg_xell;
 inline static std::array<std::atomic_uint64_t,6> last_marker_frame_ids{};
 inline static std::atomic_uint64_t last_present_start_frame_id=0;
 inline static std::atomic_uint32_t presents_without_input=0, fps_limit_interval_us=0;
 inline static std::atomic<double> last_sleep_ms=0;
 inline static FrameReport frame_reports[16]{};
 static API device_api(const InputContext& c,IUnknown*){return c.api;}
 static API register_call(const InputContext&,IUnknown*);
 static void observe_timeline_owner(const InputContext&);
 static bool legacy_inputs_compatible(bool nativeFfx);
 static bool reports_frame_generation(LowLatencyInput){return false;}
 static void mark_frame_generation(LowLatencyInput){}
 static bool dlssg_types_presents(){return false;}
 static SleepMode& get_sleep_copy(LowLatencyInput v){return sleep_mode_copies[static_cast<size_t>(v)];}
 static void set_legacy_input_running(bool);
 static LowLatencyInput default_input();
 static std::optional<LowLatencyInput> forced_input(){return std::nullopt;}
 static bool update_low_latency_tech(IUnknown*,API,std::optional<LowLatencyMode> =std::nullopt);
 static void apply_sleep_mode(LowLatencyTech*);
 static std::optional<InputResult> tv_sleep(const InputContext&,const std::shared_ptr<LowLatencyTech>&,std::optional<uint32_t>){return {};}
 static void note_tv_marker(const InputContext&,const MarkerParams&,bool,TvCadence::Quality,uint64_t){assert(false);}
 static InputResult set_sleep_mode(const InputContext&,IUnknown*,SleepMode*);
 static InputResult sleep(const InputContext&,IUnknown*,std::optional<uint32_t> =std::nullopt);
 static InputResult set_marker(const InputContext&,IUnknown*,const MarkerParams&,bool =true);
 static InputResult set_async_marker(const InputContext&,ID3D12CommandQueue*,const MarkerParams&);
 static flag_set<LowLatencyInput> get_avaliable_inputs(){return avaliableInputs;}
 static void add_marker_to_report(const MarkerParams&){}
};
namespace LegacyLatency { bool CheckTimelineOwner(); void Prepare(ID3D12Device*);
 void PresentStart();void PresentEnd(bool);uint32_t FrameId();bool Running(); }
static void check(bool value,const char* message){if(!value)throw std::runtime_error(message);}
