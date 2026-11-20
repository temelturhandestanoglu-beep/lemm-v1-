#pragma once
// Test-owned provider selection boundary. No DXGI or Win32 API replacement.
enum class FGNvngxReplacement { Custom, Daniel };
struct State
{
    FGNvngxReplacement activeFgNvngx = FGNvngxReplacement::Daniel;
    static State& Instance() { static State state; return state; }
};
