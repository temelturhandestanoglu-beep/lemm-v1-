#include <cassert>
#include <cstdint>
#include <mutex>
#include <memory>
#include <optional>
#include <vector>
#include "external/streamline/sl_core_types.h"
#include "external/streamline/sl_result.h"
template<class... T>void log(T&&...){}
#define LOG_TRACE(...) log(__VA_ARGS__)
#define LOG_DEBUG(...) log(__VA_ARGS__)
#define LOG_WARN(...) log(__VA_ARGS__)
#define LOG_ERROR(...) log(__VA_ARGS__)
namespace magic_enum{template<class T>const char* enum_name(T){return "";}}
using BufferType=sl::BufferType;
enum class FGInput{DLSSG,NvngxFG,Upscaler};
enum class GameQuirk{IgnoreTagsWithoutHudlessForFG,CyberpunkHudlessState};
constexpr uint32_t D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=1,D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE=2,D3D12_RESOURCE_STATE_UNORDERED_ACCESS=4;
struct Quirks{bool skip=false;bool operator[](GameQuirk){return skip;}bool operator&(GameQuirk){return false;}};
std::vector<int> events;uint32_t observedToken=UINT32_MAX,observedViewport=UINT32_MAX;int originals=0,clears=0;std::mutex setConstantsMutex;
struct State {FGInput activeFgInput=FGInput::DLSSG;Quirks gameQuirks;sl::Constants slLastConstants{};uint32_t slLastConstantsFrame=0,slLastConstantsViewport=0;
 struct SL{using GlobalTagBatch=std::shared_ptr<int>;GlobalTagBatch beginGlobalTags(uint32_t,bool scoped=true,bool=true){return scoped?std::make_shared<int>(0):nullptr;}bool modern=true;bool modernRoute(){return modern;}void modernResource(const sl::ResourceTag&,void*,std::optional<uint32_t> token,uint32_t view,const GlobalTagBatch& = {}){events.push_back(3);observedToken=token.value_or(UINT32_MAX);observedViewport=view;}
 void modernClear(std::optional<uint32_t>,uint32_t,const GlobalTagBatch& = {}){++clears;}void reportResource(const sl::ResourceTag&,void*,std::optional<uint32_t>){events.push_back(4);}
 void modernConstants(const sl::Constants&,uint32_t t,uint32_t v){assert(setConstantsMutex.try_lock());setConstantsMutex.unlock();events.push_back(5);observedToken=t;observedViewport=v;}
 void setConstants(const sl::Constants&,uint32_t token,uint32_t viewport){
     events.push_back(6);observedToken=token;observedViewport=viewport;
 }}slFGInputs;
 static State& Instance(){static State state;return state;}};
enum class RRTagSource{SetTag,SetTagForFrame};
void probeSLResourceTag(const sl::ResourceTag&,uint32_t,uint32_t,RRTagSource){events.push_back(1);}
void probeRRResourceTag(const sl::ResourceTag&,uint32_t,uint32_t,RRTagSource){events.push_back(2);}
sl::RenderAPI renderApi=sl::RenderAPI::eD3D12;
sl::Result o_slSetTag(const sl::ViewportHandle&,const sl::ResourceTag*,uint32_t,void*){++originals;events.push_back(9);return sl::Result::eErrorFeatureMissing;}
sl::Result o_slSetTagForFrame(const sl::FrameToken&,const sl::ViewportHandle&,const sl::ResourceTag*,uint32_t,void*){++originals;events.push_back(9);return sl::Result::eErrorFeatureMissing;}
sl::Result o_slSetConstants(const sl::Constants&,const sl::FrameToken&,const sl::ViewportHandle&){++originals;events.push_back(9);return sl::Result::eErrorFeatureMissing;}
struct StreamlineHooks{static sl::Result hkslSetTag(const sl::ViewportHandle&,const sl::ResourceTag*,uint32_t,void*);static sl::Result hkslSetTagForFrame(const sl::FrameToken&,const sl::ViewportHandle&,const sl::ResourceTag*,uint32_t,void*);static sl::Result hkslSetConstants(const sl::Constants&,const sl::FrameToken&,const sl::ViewportHandle&);};
struct Token:sl::FrameToken{uint32_t token;Token(uint32_t v):token(v){}operator uint32_t()const override{return token;}};
PRODUCTION_BODIES
int main(){
 Token token(100);sl::ViewportHandle view(0);sl::Resource resource{};resource.native=reinterpret_cast<void*>(1);sl::ResourceTag tags[2];tags[0].resource=&resource;tags[0].type=sl::kBufferTypeDepth;tags[1]=tags[0];tags[1].type=sl::kBufferTypeMotionVectors;
 auto check=[&]{assert(originals==1 && events.back()==9);originals=0;events.clear();};
 assert(StreamlineHooks::hkslSetTagForFrame(token,view,tags,2,nullptr)==sl::Result::eErrorFeatureMissing);assert((events==std::vector<int>{1,2,3,1,2,3,9}));assert(observedToken==100&&observedViewport==0);check();
 State::Instance().gameQuirks.skip=true;StreamlineHooks::hkslSetTagForFrame(token,view,tags,2,nullptr);assert((events==std::vector<int>{1,2,1,2,9}));check();State::Instance().gameQuirks.skip=false;
 tags[0].resource=nullptr;StreamlineHooks::hkslSetTag(view,tags,1,nullptr);assert((events==std::vector<int>{1,2,3,9}));assert(observedToken==UINT32_MAX);check();
 tags[0].type=sl::kBufferTypeBackbuffer;StreamlineHooks::hkslSetTag(view,tags,1,nullptr);assert((events==std::vector<int>{1,2,3,9}));check();
 StreamlineHooks::hkslSetTagForFrame(token,view,nullptr,0,nullptr);assert(clears==1);check();
 State::Instance().slFGInputs.modern=false;tags[0].resource=&resource;tags[0].type=sl::kBufferTypeDepth;StreamlineHooks::hkslSetTagForFrame(token,view,tags,1,nullptr);assert((events==std::vector<int>{1,2,4,9}));check();
 renderApi=sl::RenderAPI::eD3D11;StreamlineHooks::hkslSetTagForFrame(token,view,tags,1,nullptr);assert((events==std::vector<int>{9}));check();renderApi=sl::RenderAPI::eD3D12;
 State::Instance().slFGInputs.modern=true;sl::Constants constants;StreamlineHooks::hkslSetConstants(constants,token,view);assert((events==std::vector<int>{5,9}));assert(observedToken==100&&observedViewport==0);check();
 State::Instance().slFGInputs.modern=false;
 sl::ViewportHandle secondary(3);Token later(101);
 StreamlineHooks::hkslSetConstants(constants,later,secondary);
 assert((events==std::vector<int>{6,9}));assert(observedToken==101&&observedViewport==3);check();
 State::Instance().activeFgInput=FGInput::Upscaler;StreamlineHooks::hkslSetConstants(constants,token,view);assert((events==std::vector<int>{9}));check();
}
