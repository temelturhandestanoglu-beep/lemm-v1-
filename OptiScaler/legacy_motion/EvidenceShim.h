#pragma once
// Lemmylevni 2.0: the F5 sources were taken from Lemmylevni 1.1.x, where each D3D12 call was wrapped by its fault
// evidence recorder (diagnostics/FaultEvidenceOperations.h). That recorder is not part of the OpenNR base, so these
// wrappers only run the call and hand its result back. Same call order, same results; nothing is recorded.
#include <utility>

namespace LmvEvidence
{
enum class Site
{
    F5SceneCut,
    FlowBytecode,
    FlowCreateHeap,
    FlowCreatePipeline,
    FlowCreateRoot,
    FlowSerializeRoot,
    TrustBytecode,
    TrustCreateHeap,
    TrustCreatePipeline,
    TrustCreateResource,
    TrustCreateRoot,
    TrustSerializeRoot,
};
struct Details
{
    int role = 0;
};
inline Details Role(int role) { return { role }; }
template <class F> inline auto HResult(Site, F&& call, Details = {}) { return std::forward<F>(call)(); }
template <class F> inline auto Lookup(Site, F&& call, Details = {}) { return std::forward<F>(call)(); }
template <class F> inline bool Boolean(Site, F&& call, Details = {})
{
    return static_cast<bool>(std::forward<F>(call)());
}
} // namespace LmvEvidence
