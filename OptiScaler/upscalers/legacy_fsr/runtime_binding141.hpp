#pragma once
#include <cstddef>
namespace lemmylevni::legacy {
// Separate translation unit keeps the existing and 2.4.0 SDK headers isolated.
using RawSdkProcedure141=void(*)();
struct RuntimeBinding141 {
 void* module=nullptr;RawSdkProcedure141 create=nullptr,destroy=nullptr,query=nullptr,dispatch=nullptr;
 void(*release)(void*)=nullptr;
 std::size_t createBytes=0,dispatchBytes=0,providerBytes=0,versionsBytes=0,backendBytes=0;
};
// Called on the same initialization boundary as the existing FFX hook owner,
// after OptiScaler initialization; not from DllMain or arbitrary racing threads.
bool RetainRuntimeDx12_141(RuntimeBinding141&);
}
