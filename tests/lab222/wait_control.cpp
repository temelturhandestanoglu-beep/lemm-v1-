// Fault injection for the WARP test harness. The generated method comes from tests/warp214.h.
#include <string>
#include <cstdio>
#include <cstdint>
#include <cassert>
using UINT64=uint64_t;using HRESULT=int;using DWORD=unsigned;constexpr auto WAIT_FAILED=~0u,WAIT_OBJECT_0=0u;
#define SUCCEEDED(x) ((x)>=0)
enum Mode { immediate, normal, wait_failed, under_signal, removed, event_failed,create_failed,sentinel } mode;
using HANDLE = void*;
constexpr int FALSE = 0, INFINITE=-1;
unsigned handles=0;
HANDLE CreateEventW(void*,int,int,void*){if(mode==create_failed)return nullptr; ++handles; return &handles;}
void CloseHandle(HANDLE h){assert(h==&handles && handles==1); --handles;}
struct Fence {
    uint64_t done=0;
    uint64_t GetCompletedValue()const{return done;}
    int SetEventOnCompletion(uint64_t wanted, HANDLE event){
        if(mode==event_failed)return -1;
        if(!event && mode!=under_signal)done=wanted;
        return 0;
    }
};
struct Queue {
    int Signal(Fence* f, uint64_t v){if(mode==immediate)f->done=v;if((mode==removed||mode==sentinel))f->done=UINT64_MAX;return 0;}
};
struct Device {int GetDeviceRemovedReason(){return mode==removed?-1:0;}};
Fence* current;
int WaitForSingleObject(HANDLE,int){if(mode==wait_failed)return -1;if(mode!=under_signal)++current->done;return 0;}
[[noreturn]] void Fail(const char* x){throw x;}
void Check(int code,const char* x){if(code<0)Fail(x);}
template<class T>struct Ptr {
    T obj{};
    T* Get(){return &obj;}
    T* operator->(){return &obj;}
};
struct Test {
    uint64_t value=0;
    Ptr<Fence> fence;
    Ptr<Queue> queue;
    Ptr<Device> device;
@wait@
};
int main(){
    for(unsigned i=0;i<8;++i) {
        mode=Mode(i);
        Test t;
        current=t.fence.Get();
        const char* diagnostic="OK";
        try {t.Wait();}catch(const char* msg){diagnostic=msg;}
        assert(handles==0);
        assert((std::string(diagnostic)=="OK")==bool(i<2));
        printf("case=%u result=%s expectedTicket=%zu done=%zu\n",i,diagnostic,t.value,current->done);
    }
}
