#include <dlssnr/backend/Kind.h>
#include <cassert>
#include <array>
#include <iostream>
int main()
{
    using namespace DlssNr::Backend;
    for (const auto* name : {"", "auto", "Mochizuki", "MOCHIZUKI", "lmxxf", "daniel", "Daniel010",
                             "NeuralHub010", "rdna2", "hexneural", "unknown"})
        assert(ParseKind(name) == Kind::Mochizuki);
    for (const auto* name : {"off", "Off", "none", "NONE"})
        assert(ParseKind(name) == Kind::Off);
    std::cout << "legacy choices migrate, explicit opt-out survives" << std::endl;
}
