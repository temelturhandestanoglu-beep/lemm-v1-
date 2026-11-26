#pragma once
#include <array>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <exception>
#include <mutex>

// Stage observations contain no inferred engine frame, GPU completion, or
// displayed-frame identity. Storage is fixed: one latest sample per stage.
namespace Lemmylevni::Diagnostics::Stage103
{
enum class Kind : unsigned { ProviderDestroy,HostSdk,FenceWait,SwapchainRelease,Count };
enum class Phase : unsigned { Unseen,Running,Returned,Exception,NotReturned };
enum class Domain : unsigned { XeFG,FFX,NGX,Win32Wait,ComRefcount,HResult };
enum class Use : unsigned { Unknown,First,Subsequent };
inline const char* Name(Kind kind)
{
    constexpr const char* names[]={"providerDestroyMs","hostSdkCallMs","fenceWaitMs","swapchainReleaseMs"};
    const auto i=static_cast<unsigned>(kind);return i<std::size(names)?names[i]:"unknown";
}
inline const char* Name(Phase phase)
{
    constexpr const char* names[]={"unseen","running","returned","exception","not-returned"};
    const auto i=static_cast<unsigned>(phase);return i<std::size(names)?names[i]:"unknown";
}
inline const char* Name(Domain domain)
{
    constexpr const char* names[]={"XeFG","FFX","NGX","Win32Wait","COM-refcount","HRESULT"};
    const auto i=static_cast<unsigned>(domain);return i<std::size(names)?names[i]:"unknown";
}
using Clock=std::chrono::steady_clock;
struct Sample {
    Kind kind=Kind::ProviderDestroy;Phase phase=Phase::Unseen;Domain domain=Domain::HResult;
    std::array<char,64> site{};
    std::uint64_t serial=0,result=0,qpcStart=0,qpcEnd=0;
    std::uint32_t pid=0,threadId=0;
    std::uintptr_t owner=0;
    bool hasResult=false,success=false;
    Use use=Use::Unknown;
    double durationMs=0,elapsedMs=0;
    Clock::time_point started{};
};
struct Counters {
    std::uint64_t entered=0,returned=0,failed=0,exceptions=0,notReturned=0;
    double maxReturnedMs=0;
};
struct Platform {std::uint32_t pid=0,threadId=0;std::uint64_t qpc=0;};
using Observer=void(*)(const Sample&);
using PlatformReader=Platform(*)();
inline std::atomic<Observer> observer=nullptr;
inline std::atomic<PlatformReader> platform=nullptr;
inline std::mutex mutex;
inline auto latest=[] {
    std::array<Sample,static_cast<unsigned>(Kind::Count)> result{};
    for(unsigned i=0;i<result.size();++i)result[i].kind=static_cast<Kind>(i);
    return result;
}();
inline std::array<Counters,static_cast<unsigned>(Kind::Count)> counters{};
inline std::uint64_t next=1;
inline void SetObserver(Observer value){observer.store(value,std::memory_order_release);}
inline void SetPlatform(PlatformReader value){platform.store(value,std::memory_order_release);}
inline Platform ReadPlatform(){if(const auto fn=platform.load(std::memory_order_acquire))return fn();return {};}
inline void Emit(const Sample& value) noexcept
{if(const auto fn=observer.load(std::memory_order_acquire))try{fn(value);}catch(...){} }
inline Sample Read(Kind kind)
{
    std::lock_guard lock(mutex);const auto i=static_cast<unsigned>(kind);
    if(i>=latest.size())return {};
    auto result=latest[i];
    if(result.phase==Phase::Running)result.elapsedMs=std::chrono::duration<double,std::milli>(Clock::now()-result.started).count();
    return result;
}
inline auto ReadAll()
{
    std::lock_guard lock(mutex);auto result=latest;const auto now=Clock::now();
    for(auto& s:result)if(s.phase==Phase::Running)s.elapsedMs=std::chrono::duration<double,std::milli>(now-s.started).count();
    return result;
}
inline Counters Statistics(Kind kind)
{std::lock_guard lock(mutex);const auto i=static_cast<unsigned>(kind);return i<counters.size()?counters[i]:Counters{};}
class Scope
{
    Sample sample;
    int exceptions=std::uncaught_exceptions();
    bool finished=false;
    void Finish(Phase phase,std::uint64_t code=0,bool success=false)
    {
        if(finished || !sample.serial)return;
        finished=true;sample.phase=phase;sample.qpcEnd=ReadPlatform().qpc;
        sample.durationMs=sample.elapsedMs=std::chrono::duration<double,std::milli>(Clock::now()-sample.started).count();
        sample.hasResult=phase==Phase::Returned;sample.result=code;sample.success=success;
        {
            std::lock_guard lock(mutex);const auto i=static_cast<unsigned>(sample.kind);auto& total=counters[i];
            if(phase==Phase::Returned){++total.returned;if(!success)++total.failed;
                if(sample.durationMs>total.maxReturnedMs)total.maxReturnedMs=sample.durationMs;}
            else if(phase==Phase::Exception)++total.exceptions;
            else ++total.notReturned;
            // A late older call never relabels the newer invocation's status.
            if(latest[i].serial==sample.serial)latest[i]=sample;
        }
        Emit(sample);
    }
  public:
    Scope(Kind kind,const char* site,std::uintptr_t owner,Domain domain,Use use=Use::Unknown)
    {
        const auto i=static_cast<unsigned>(kind);if(i>=latest.size())return;
        sample.kind=kind;sample.domain=domain;sample.owner=owner;sample.phase=Phase::Running;sample.use=use;
        std::snprintf(sample.site.data(),sample.site.size(),"%s",site?site:"");
        const auto context=ReadPlatform();sample.pid=context.pid;sample.threadId=context.threadId;sample.qpcStart=context.qpc;
        sample.started=Clock::now();
        {std::lock_guard lock(mutex);if(next==UINT64_MAX)return;sample.serial=next++;latest[i]=sample;++counters[i].entered;}
        Emit(sample);
    }
    Scope(const Scope&)=delete;
    void Returned(std::uint64_t result,bool success){Finish(Phase::Returned,result,success);}
    ~Scope(){try{Finish(std::uncaught_exceptions()>exceptions?Phase::Exception:Phase::NotReturned);}catch(...){} }
};
}

#if defined(_WIN32)
#include <windows.h>
#include <SysUtils.h>
namespace Lemmylevni::Diagnostics::Stage103
{
struct LastErrorScope
{
    const DWORD saved=GetLastError();
    ~LastErrorScope(){SetLastError(saved);}
};
inline bool TraceEnabled()
{static const bool enabled=[] {char value[4]{};return GetEnvironmentVariableA("LEMMYLEVNI_STABILITY_TRACE",value,sizeof(value))==1&&value[0]=='1';}();return enabled;}
inline Platform NativePlatform()
{LastErrorScope error;LARGE_INTEGER q{};QueryPerformanceCounter(&q);return {GetCurrentProcessId(),GetCurrentThreadId(),static_cast<std::uint64_t>(q.QuadPart)};}
inline void NativeEmit(const Sample& sample)
{
    LastErrorScope error;
    if(!TraceEnabled())return;
    // All production site names are bounded static ASCII identifiers. Escape
    // defensively so a diagnostic label cannot break the JSON record.
    char site[128]{};std::size_t at=0;
    for(const unsigned char c:sample.site){if(!c)break;if(c<32)continue;if(c=='"'||c=='\\')site[at++]='\\';site[at++]=static_cast<char>(c);}
    char code[32]="null",success[8]="null",end[32]="null",duration[64]="null";
    if(sample.hasResult){std::snprintf(code,sizeof(code),"%llu",static_cast<unsigned long long>(sample.result));std::snprintf(success,sizeof(success),"%s",sample.success?"true":"false");}
    if(sample.phase!=Phase::Running){std::snprintf(end,sizeof(end),"%llu",static_cast<unsigned long long>(sample.qpcEnd));std::snprintf(duration,sizeof(duration),"%.6f",sample.durationMs);}
    char json[1024]{};
    std::snprintf(json,sizeof(json),"{\"schema\":1,\"pid\":%u,\"threadId\":%u,\"spanId\":%llu,\"metric\":\"%s\",\"site\":\"%s\",\"owner\":\"0x%llx\",\"phase\":\"%s\",\"qpcStart\":%llu,\"qpcEnd\":%s,\"durationMs\":%s,\"resultDomain\":\"%s\",\"nativeResult\":%s,\"success\":%s,\"firstUse\":%s}",
        sample.pid,sample.threadId,static_cast<unsigned long long>(sample.serial),Name(sample.kind),site,
        static_cast<unsigned long long>(sample.owner),Name(sample.phase),static_cast<unsigned long long>(sample.qpcStart),end,duration,Name(sample.domain),code,success,
        sample.use==Use::First?"true":sample.use==Use::Subsequent?"false":"null");
    LOG_INFO("LEMMYLEVNI_STAGE103 {}",json);
}
inline Kind Install(Kind kind)
{static const bool ready=[] {SetPlatform(NativePlatform);SetObserver(NativeEmit);return true;}();(void)ready;return kind;}
class NativeScope : public Scope
{
  public:
    NativeScope(Kind kind,const char* site,std::uintptr_t owner,Domain domain,Use use=Use::Unknown):Scope(Install(kind),site,owner,domain,use){}
    void Returned(std::uint64_t result,bool success){LastErrorScope error;Scope::Returned(result,success);}
};
}
#else
namespace Lemmylevni::Diagnostics::Stage103 {using NativeScope=Scope;}
#endif
