#pragma once
#include <d3d11.h>

namespace AmdPresentExperimental
{
// A game's pending occlusion test must not skip the input copy or the return copy.
// Restore both parts of the predicate before issuing any other command on the context.
inline void CopyUnconditional11(ID3D11DeviceContext* context, ID3D11Texture2D* dest, ID3D11Texture2D* source)
{
    struct Restore
    {
        ID3D11DeviceContext* context;
        ID3D11Predicate* predicate;
        BOOL comparison;
        ~Restore()
        {
            if (predicate)
            {
                context->SetPredication(predicate, comparison);
                predicate->Release(); // GetPredication returned an owned reference.
            }
        }
    } saved { context, nullptr, FALSE };
    context->GetPredication(&saved.predicate, &saved.comparison);
    if (saved.predicate)
        context->SetPredication(nullptr, FALSE);
    context->CopyResource(dest, source);
}
} // namespace AmdPresentExperimental
