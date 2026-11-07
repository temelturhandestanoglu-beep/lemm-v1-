#pragma once
#include "GpuFence.h"
#include "DeferredRelease.h"
#include <vector>
namespace GpuRetirement {
class Batch {
 ID3D12Fence* fence;UINT64 target;std::vector<IUnknown*> objects;std::vector<HANDLE> handles;
 public:
 Batch(ID3D12Fence* f,UINT64 t):fence(f),target(t){if(fence)fence->AddRef();}
 ~Batch(){for(auto* o:objects)o->Release();for(auto h:handles)CloseHandle(h);if(fence)fence->Release();}
 template<class T>void Take(T*& object){if(object){objects.push_back(object);object=nullptr;}}
 template<class T>void Keep(T* object){if(object){object->AddRef();objects.push_back(object);}}
 void TakeHandle(HANDLE& h){if(h){handles.push_back(h);h=nullptr;}}
 void Schedule(){DeferredRelease::EnqueueWhen([this]{auto s=GpuFence::Read(fence,target);return s==GpuFence::State::Complete||s==GpuFence::State::Removed;},[this]{delete this;});}
 // Raw captures deliberately retain an unprovable GPU lifetime if scheduling is dropped at shutdown.
};
}
