#pragma once
enum class FGNvngxReplacement { Custom, Daniel };
enum class FGOutput { NoFG, DLSSG };
struct State {
    FGNvngxReplacement activeFgNvngx = FGNvngxReplacement::Daniel;
    FGOutput activeFgOutput = FGOutput::DLSSG;
    bool reflexLimitsFps = false;
    static State& Instance() { static State state; return state; }
};
