// Controlled, split game/worker clocks at Win32 boundaries only.
#pragma once
#include <algorithm>
#include <atomic>
#include <condition_variable>
#include <cstdint>
#include <cstring>
#include <mutex>
#include <thread>
#include <vector>
using DWORD=uint32_t; using BOOL=int; using HANDLE=void*;
using VOID=void; using PTP_CALLBACK_INSTANCE=void*;
#define CALLBACK
#define INVALID_HANDLE_VALUE ((HANDLE)(intptr_t)-1)
constexpr BOOL TRUE=1,FALSE=0;
constexpr DWORD INFINITE=~0u, WAIT_OBJECT_0=0, WAIT_TIMEOUT=258, DUPLICATE_SAME_ACCESS=2;
constexpr DWORD ERROR_IO_PENDING=997,ERROR_IO_INCOMPLETE=996,ERROR_OPERATION_ABORTED=995;
constexpr DWORD ERROR_TIMEOUT=1460,ERROR_BROKEN_PIPE=109,ERROR_INVALID_DATA=13,ERROR_NOT_ENOUGH_MEMORY=8;
struct OVERLAPPED { HANDLE hEvent=nullptr; };
namespace Fixture {
struct Event {std::atomic<bool> set{false};};
inline Event pipe,peer;
inline thread_local uint64_t now=1000;
inline thread_local DWORD error=0;
inline std::thread worker;
inline std::mutex lock;
inline std::condition_variable changed;
inline std::vector<unsigned char> input,output;
inline size_t cursor=0;
inline unsigned waitNumber=0, pauseAt=0, finalAt=0, killCount=0, cancelCount=0, perPart=0;
inline bool parked=false, resume=false, death=false, hang=false;
inline unsigned char* target=nullptr;
inline DWORD count=0;
inline bool writing=false,cancelled=false;
inline void WaitPark(){
 std::unique_lock g(lock);changed.wait(g,[]{return parked;});
}
inline void Wake(){
 {std::lock_guard g(lock);resume=true;} changed.notify_all();worker.join();
}
}
inline DWORD GetLastError(){return Fixture::error;}
inline void SetLastError(DWORD e){Fixture::error=e;}
inline uint64_t GetTickCount64(){return Fixture::now;}
inline HANDLE GetCurrentProcess(){return &Fixture::peer;}
inline BOOL DuplicateHandle(HANDLE,HANDLE source,HANDLE,HANDLE* dest,DWORD,BOOL,DWORD){*dest=source;return TRUE;}
inline HANDLE CreateEventW(void*,BOOL,BOOL,void*){return new Fixture::Event;}
inline BOOL CloseHandle(HANDLE h){if(h!=&Fixture::pipe && h!=&Fixture::peer)delete static_cast<Fixture::Event*>(h);return TRUE;}
inline BOOL ResetEvent(HANDLE h){static_cast<Fixture::Event*>(h)->set=false;return TRUE;}
inline BOOL SetEvent(HANDLE h){static_cast<Fixture::Event*>(h)->set=true;return TRUE;}
inline DWORD WaitForSingleObject(HANDLE h,DWORD timeout){
 if(static_cast<Fixture::Event*>(h)->set)return WAIT_OBJECT_0;
 Fixture::now+=timeout;return WAIT_TIMEOUT;
}
inline BOOL StartIo(void* data,DWORD n,bool write){
 Fixture::target=static_cast<unsigned char*>(data);Fixture::count=std::min<DWORD>(n,16);
 Fixture::writing=write;Fixture::cancelled=false;SetLastError(ERROR_IO_PENDING);return FALSE;
}
inline BOOL ReadFile(HANDLE,void* data,DWORD n,DWORD*,OVERLAPPED*){return StartIo(data,n,false);}
inline BOOL WriteFile(HANDLE,const void* data,DWORD n,DWORD*,OVERLAPPED*){return StartIo(const_cast<void*>(data),n,true);}
inline DWORD WaitForMultipleObjects(DWORD,const HANDLE*,BOOL,DWORD timeout){
 using namespace Fixture;
 ++waitNumber;
 if(pauseAt && waitNumber==pauseAt){
  std::unique_lock g(lock);parked=true;changed.notify_all();changed.wait(g,[]{return resume;});
  if(death){peer.set=true;return WAIT_OBJECT_0+1;}
  if(hang){now+=timeout;return WAIT_TIMEOUT;}
 }
 unsigned delay=perPart;
 if(!writing && finalAt && cursor+count==input.size() && now<finalAt)delay=finalAt-now;
 if(delay>timeout){now+=timeout;return WAIT_TIMEOUT;}now+=delay;return WAIT_OBJECT_0;
}
inline BOOL CancelIoEx(HANDLE,OVERLAPPED*){++Fixture::cancelCount;Fixture::cancelled=true;return TRUE;}
inline BOOL GetOverlappedResult(HANDLE,OVERLAPPED*,DWORD* n,BOOL wait){
 using namespace Fixture;
 if(wait) std::terminate();
 if(cancelled){SetLastError(ERROR_OPERATION_ABORTED);return FALSE;}
 *n=count;
 if(writing)output.insert(output.end(),target,target+count);
 else {if(cursor+count>input.size())return FALSE;std::memcpy(target,input.data()+cursor,count);cursor+=count;}
 return TRUE;
}
inline BOOL TerminateProcess(HANDLE,DWORD){++Fixture::killCount;Fixture::peer.set=true;return TRUE;}
inline BOOL TrySubmitThreadpoolCallback(void(*run)(void*,void*),void* object,void*){
 Fixture::worker=std::thread([=]{run(nullptr,object);});return TRUE;
}
