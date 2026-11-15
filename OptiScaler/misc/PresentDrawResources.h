#pragma once
#include <unknwn.h>
#include <vector>

namespace GpuRetirement { class Batch; }

// Strong references for one physical swap-chain command list. The vector
// retains its capacity across completed frames; only teardown needs a batch.
class PresentDrawResources
{
    std::vector<IUnknown*> objects;

  public:
    PresentDrawResources() = default;
    PresentDrawResources(const PresentDrawResources&) = delete;
    PresentDrawResources& operator=(const PresentDrawResources&) = delete;
    ~PresentDrawResources();
    void Keep(IUnknown* object);
    void Release(GpuRetirement::Batch* pending = nullptr);
};
