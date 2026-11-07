#pragma once
#include <d3d12.h>
#include <windows.h>
namespace GpuFence {
enum class State { Pending, Complete, Removed, Unavailable };
inline State Classify(UINT64 value,UINT64 target){return value==UINT64_MAX?State::Removed:value>=target?State::Complete:State::Pending;}
inline State Read(ID3D12Fence* fence,UINT64 target){return fence?Classify(fence->GetCompletedValue(),target):State::Unavailable;}
inline bool Wait(ID3D12Fence* fence,HANDLE event,UINT64 target,DWORD milliseconds){
 auto state=Read(fence,target);if(state==State::Complete)return true;
 if(state!=State::Pending||!event||FAILED(fence->SetEventOnCompletion(target,event)))return false;
 return WaitForSingleObject(event,milliseconds)==WAIT_OBJECT_0&&Read(fence,target)==State::Complete;
}
}
