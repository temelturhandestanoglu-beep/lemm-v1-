#include <chrono>
#include <string>
#include <vector>
#include <cstdarg>
struct TestClock {using real=std::chrono::steady_clock;using time_point=real::time_point;static inline time_point value=time_point{}+std::chrono::seconds(10);static time_point now(){return value;}};
using IFGFeature_Dx12=XeFG_Dx12;
struct ImVec4{ImVec4(float,float,float,float){}};
inline ImVec4 StatusError(){return {1,0,0,1};}inline ImVec4 toneMapColor(ImVec4 c){return c;}
namespace ImGui{inline std::vector<std::string> labels;inline void Text(const char* s,...){labels.emplace_back(s);}inline void TextColored(ImVec4,const char* s,...){labels.emplace_back(s);}inline void SameLine(){}}
namespace ReflexHooks{inline bool hooked=true;inline bool isReflexHooked(){return hooked;}}
struct ScopedCard{static bool Shows(const char*){return true;}~ScopedCard(){}};
inline void SeparatorWithHelpMarker(const char*,const char*){}
// PRODUCTION
int main(){
 static XeFG_Dx12 fg;static Swap chain;State::Instance().currentFG=&fg;State::Instance().currentFGSwapchain=&chain;
 auto reset=[&]{fg.serial=0;fg.contextGeneration=1;fg.statusGeneration=1;fg.epoch=1;fg.starts=fg.presents=0;fg.tagged.clear();fg.highWatermark=0;fg.ownerKnown=true;fg.failResource=false;fg.active=true;*Config::Instance()=Config{};// Preserve the claimed COM identity and atomic reference count across cases.
 chain.backbuffer=nullptr;chain.owner=77;chain.generation=1;chain.nativeIdentity=77;chain.format=DXGI_FORMAT_R8G8B8A8_UNORM;auto& s=State::Instance();s.currentFG=&fg;s.currentFGSwapchain=&chain;s.fgLastFrame=1000;s.dlssgLastFrame=0;s.activeFgOutput=FGOutput::XeFG;s.activeFgInput=FGInput::DLSSG;s.swapchainInteropApi=SwapchainInteropApi::None;ReflexHooks::hooked=true;TestClock::value=TestClock::time_point{}+std::chrono::seconds(10);};
 auto constants=[] {sl::Constants c;c.depthInverted=c.motionVectorsJittered=c.motionVectorsDilated=c.orthographicProjection=c.reset=sl::Boolean::eFalse;c.mvecScale={0.5f,-1.0f};c.jitterOffset={0.25f,-0.25f};c.cameraNear=0.1f;c.cameraFar=1000;c.cameraFOV=1.0f;c.cameraAspectRatio=16.0f/9.0f;return c;};
 ID3D12Resource depth,motion;motion.desc.Format=DXGI_FORMAT_R16G16_FLOAT;
 sl::Resource d{},m{};d.native=&depth;m.native=&motion;sl::ResourceTag td{},tm{};td.type=sl::kBufferTypeDepth;td.resource=&d;tm.type=sl::kBufferTypeMotionVectors;tm.resource=&m;td.lifecycle=tm.lifecycle=sl::eValidUntilPresent;td.extent=tm.extent=sl::Extent{0,0,1600,900};
 auto feed=[&](Sl_Inputs& input,uint32_t token){assert(input.modernConstants(constants(),token,0));assert(input.modernResource(td,nullptr,token,0));assert(input.modernResource(tm,nullptr,token,0));};
 auto prepare=[&](Sl_Inputs& input,uint32_t token){feed(input,token);input.modernMarkPresent(token);fg.Mutex.lock(2);bool ok=input.modernPresent(&fg);FinishNativePresent103(input,fg);fg.Mutex.unlockThis(2);assert(ok);};
 int checks=0,failures=0;
 auto expect=[&](Sl_Inputs& input,const char* expected,const char* name){ImGui::labels.clear();const auto starts=fg.starts,presents=fg.presents;const auto tags=fg.tagged.size();RenderPanel(input);bool found=std::find(ImGui::labels.begin(),ImGui::labels.end(),expected)!=ImGui::labels.end();bool readonly=starts==fg.starts&&presents==fg.presents&&tags==fg.tagged.size();++checks;if(!found||!readonly){++failures;std::cout<<"FAIL "<<name<<" expected="<<expected<<" actual=";for(auto& l:ImGui::labels)std::cout<<l<<'|';std::cout<<"\n";}else std::cout<<"PASS "<<name<<"\n";};
 reset();{Sl_Inputs input;State::Instance().fgLastFrame=State::Instance().dlssgLastFrame=0;expect(input,"Waiting for input","startup-zero-counters-not-on");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);expect(input,"Input prepared","modern-accepted-not-legacy-off");ReflexHooks::hooked=false;expect(input,"Input prepared","observed-input-not-hidden-by-reflex-label");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);assert(input.modernConstants(constants(),100,0));expect(input,"Input received","constants-received-not-generated-proof");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);auto c=constants();c.orthographicProjection=sl::Boolean::eTrue;assert(!input.modernConstants(c,100,0));State::Instance().fgLastFrame=State::Instance().dlssgLastFrame=0;expect(input,"Waiting for input","rejected-modern-not-legacy-on");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);TestClock::value+=std::chrono::seconds(2);expect(input,"Waiting for input","stale-paused-input");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);++chain.generation;expect(input,"Waiting for input","resize-source-generation");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);++fg.statusGeneration;expect(input,"Waiting for input","provider-reset-generation");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);XeFG_Dx12 replacement;State::Instance().currentFG=&replacement;expect(input,"Waiting for input","provider-replacement");State::Instance().currentFG=&fg;}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);input.selectModernViewport(0,false);expect(input,"Waiting for input","viewport-disabled");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);input.modernClear(100,0);expect(input,"Waiting for input","poisoned-input");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);assert(input.modernConstants(constants(),102,0));expect(input,"Input received","next-frame-not-old-prepared");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);feed(input,100);input.modernMarkPresent(100);fg.failResource=true;fg.Mutex.lock(2);assert(!input.modernPresent(&fg));FinishNativePresent103(input,fg);fg.Mutex.unlockThis(2);expect(input,"Waiting for input","sdk-rejection-not-prepared");}
 reset();{Sl_Inputs input;assert(input.modernResource(td,nullptr,std::nullopt,0));State::Instance().fgLastFrame=10;State::Instance().dlssgLastFrame=9;expect(input,"ON","legacy-global-only-retained");fg.active=false;expect(input,"ACTIVATE FG","legacy-disabled-retained");}
 reset();{Sl_Inputs input;State::Instance().activeFgOutput=FGOutput::FSRFG;expect(input,"OFF","non-xefg-legacy-retained");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);TestClock::value+=std::chrono::seconds(1);expect(input,"Input prepared","freshness-boundary-inclusive");TestClock::value+=std::chrono::milliseconds(1);expect(input,"Waiting for input","freshness-after-boundary");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);TestClock::value-=std::chrono::seconds(1);expect(input,"Waiting for input","clock-reversal-conservative");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);++chain.nativeIdentity;expect(input,"Waiting for input","native-source-replaced");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);chain.generation=0;expect(input,"Waiting for input","unknown-native-source");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);++fg.statusGeneration;expect(input,"Waiting for input","context-before-next-input");prepare(input,102);expect(input,"Input prepared","context-receipts-recover");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);++chain.generation;prepare(input,102);expect(input,"Input prepared","resized-source-recovers");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);input.selectModernViewport(1,true);expect(input,"Waiting for input","ambiguous-viewport");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);std::atomic<bool> entered{false},finish{false};std::thread owner([&]{std::lock_guard hold(input._modern->mutex);entered=true;while(!finish.load())std::this_thread::yield();});while(!entered.load())std::this_thread::yield();expect(input,"Waiting for input","metadata-contention-does-not-block");finish=true;owner.join();expect(input,"Input prepared","metadata-contention-recovers");}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);fg.Mutex.lock(9);expect(input,"Input prepared","ui-does-not-acquire-provider-mutex");fg.Mutex.unlockThis(9);}
 reset();{Sl_Inputs input;input.selectModernViewport(0,true);prepare(input,100);fg.active=false;expect(input,"Input prepared","prepared-input-is-not-output-on");}
 std::cout<<"RESULT "<<checks-failures<<"/"<<checks<<" failed="<<failures<<"\n";return failures?1:0;
}
