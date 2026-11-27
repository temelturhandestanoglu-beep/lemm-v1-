#pragma once
#include "MochizukiNativeGate.h"
#include "MochizukiNativeFence.h"
#include "nr_gpu_completion.hpp"
#include <cstdint>
struct IUnknown;
struct ID3D11DeviceContext;
struct ID3D12GraphicsCommandList;
struct ID3D12Resource;

namespace nr::embedded {
using Lease = mochi::native::AdmissionGate::Lease;
struct Pending { uint64_t tails = 0, tickets = 0, workers = 0; bool unknown = false; };
#if defined(NR_EMBEDDED_OWNER) && NR_EMBEDDED_OWNER
mochi::native::AdmissionGate& owner();
inline Lease admit() { return owner().acquire(); }
inline bool enabled() { return owner().owns_thread() || owner().snapshot().state == mochi::native::State::Active; }
inline bool admitted() { return owner().owns_thread(); }
void observe(const nr::gpu::Ticket&);
void produced(const nr::gpu::Ticket&);
void fault(mochi::native::Reason);
void settings_changed();
bool query_states(const void*, uint32_t[5]);
void hold_resource(IUnknown*, const nr::gpu::Ticket&);
bool writable_resource(IUnknown*);
void record_d3d11(ID3D11DeviceContext*, IUnknown*, IUnknown* = nullptr);
void hold_ffx_dispatch(const void* context, uint64_t frame, ID3D12Resource*);
void observe_ffx_dispatch(const void* context, uint64_t frame, ID3D12GraphicsCommandList*);
void hold_ffx_ui(const void* context, uint64_t frame, ID3D12Resource*);
void observe_provider_copy(ID3D12GraphicsCommandList*, ID3D12Resource* source);
bool install(const MochizukiNativeInit&, uint32_t* hooks);
Pending poll_native_owners();
#else
// These adapters are compiled only by the explicit embedded target.
struct StandaloneLease { explicit operator bool() const { return true; } };
inline StandaloneLease admit() { return {}; }
inline bool enabled() { return true; }
inline bool admitted() { return true; }
inline void produced(const nr::gpu::Ticket&) {}
inline void hold_resource(IUnknown*, const nr::gpu::Ticket&) {}
inline bool writable_resource(IUnknown*) { return true; }
inline void record_d3d11(ID3D11DeviceContext*, IUnknown*, IUnknown* = nullptr) {}
#endif
} // namespace nr::embedded
