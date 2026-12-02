#include "../OptiScaler/dlssnr/backend/Kind.h"
#include <cassert>
#include <iostream>

int main()
{
    using DlssNr::Backend::ActiveKind;
    using DlssNr::Backend::Kind;
    using DlssNr::Backend::ParseKind;

    assert(ParseKind("") == Kind::Mochizuki);
    assert(ParseKind("auto") == Kind::Mochizuki);
    assert(ParseKind("mochizuki") == Kind::Mochizuki);
    assert(ParseKind("Mochizuki") == Kind::Mochizuki);
    assert(ParseKind("MOCHIZUKI") == Kind::Mochizuki);
    assert(ParseKind("daniel") == Kind::Daniel);
    assert(ParseKind("Daniel") == Kind::Daniel);
    assert(ParseKind("DANIEL") == Kind::Daniel);
    assert(ParseKind("NeuralHub") == Kind::Daniel);
    assert(ParseKind("lmxxf") == Kind::Mochizuki);
    assert(ParseKind("LMXXF") == Kind::Mochizuki);
    assert(ParseKind("off") == Kind::Off);
    assert(ParseKind("Off") == Kind::Off);
    assert(ParseKind("none") == Kind::Off);
    assert(ParseKind("garbage") == Kind::Off);

    // The shared Lmxxf ABI is an implementation contract, not another engine.
    assert(ActiveKind(Kind::Mochizuki) == Kind::Mochizuki);
    assert(ActiveKind(Kind::Daniel) == Kind::Daniel);
    assert(ActiveKind(Kind::Off) == Kind::Off);
    assert(DlssNr::Backend::HasFrameRoute(Kind::Mochizuki));
    assert(DlssNr::Backend::HasFrameRoute(Kind::Daniel));
    assert(!DlssNr::Backend::HasFrameRoute(Kind::Off));

    std::cout << "NR motor seçimi: Mochizuki, Daniel veya Kapalı; emekli ve bilinmeyen değerler reddedildi\n";
    return 0;
}
