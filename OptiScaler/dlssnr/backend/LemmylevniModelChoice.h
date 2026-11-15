#pragma once

namespace DlssNr::LemmylevniControls
{
struct HostModelFlags { bool original, int4; };
inline constexpr HostModelFlags ModelFlags(int model)
{
    return { model == 2 || model == 3, model == 3 };
}
inline constexpr int SelectedModel(int storedModel, bool original, bool int4)
{
    return int4 ? 3 : original ? 2 : storedModel >= 0 && storedModel <= 2 ? storedModel : 0;
}
} // namespace DlssNr::LemmylevniControls
