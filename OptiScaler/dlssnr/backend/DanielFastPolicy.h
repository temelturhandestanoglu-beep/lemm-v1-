#pragma once
#include "NrFrameReceipt.h"
#include <framegen/nvngx/DanielSharedSettings.h>
#include "../../../third_party/mochizuki/windows/src/core/nr_fast.hpp"

namespace DlssNr::Backend::DanielFast
{
inline float Gain(float strength)
{
    return DanielRuntime::Shared::Finite(strength) ? nr::fast::gain(strength) : 1.f;
}
inline bool Eligible(const NrFrameReceipt& receipt, bool encodedSdr, float strength)
{
    return receipt.HasPublicOutput() && encodedSdr && DanielRuntime::Shared::Finite(strength) && strength > 1.f;
}
}
