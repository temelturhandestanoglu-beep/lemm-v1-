#pragma once
#include <dxgiformat.h>
#include <initializer_list>

namespace DlssNr::Backend::DanielFast
{
inline bool EncodedNgxInput(bool sourceSdr, DXGI_FORMAT format)
{
    return sourceSdr && (format == DXGI_FORMAT_R8G8B8A8_UNORM_SRGB || format == DXGI_FORMAT_B8G8R8A8_UNORM_SRGB);
}

// An old result can re-enter through any frame input, including a guide the
// vendor declined. Protect every input and compare canonical resource identity.
template<class Image, class Frame, class SameObject>
bool AliasesFrame(Image* target, const Frame& frame, Image* prepared, Image* model, SameObject same)
{
    if (!target) return false;
    for (auto* input : {frame.colour, prepared, model, frame.motion, frame.depth, frame.exposure})
        if (input && same(input, target)) return true;
    return false;
}
}
