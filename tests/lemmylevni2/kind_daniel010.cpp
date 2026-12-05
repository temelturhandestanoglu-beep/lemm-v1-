// NrBackend=daniel010 and neuralhub010 pick Kind::Daniel010; every value OpenNR knew keeps its kind.
#include "common.h"
#include "dlssnr/backend/Kind.h"
using namespace DlssNr::Backend;
int main()
{
    CHECK(ParseKind("daniel010") == Kind::Daniel010);
    CHECK(ParseKind("DANIEL010") == Kind::Daniel010);
    CHECK(ParseKind("neuralhub010") == Kind::Daniel010);
    CHECK(ActiveKind(Kind::Daniel010) == Kind::Daniel010);
    // OpenNR's values, unchanged.
    CHECK(ParseKind("") == Kind::Daniel);
    CHECK(ParseKind("auto") == Kind::Daniel);
    CHECK(ParseKind("daniel") == Kind::Daniel);
    CHECK(ParseKind("daniel01") == Kind::Daniel);
    CHECK(ParseKind("off") == Kind::Off);
    CHECK(ParseKind("none") == Kind::Off);
    CHECK(ParseKind("lmxxf") == Kind::Lmxxf);
    CHECK(ParseKind("rdna2") == Kind::Lmxxf);
    CHECK(ParseKind("mochizuki") == Kind::Mochizuki);
    CHECK(ParseKind("something") == Kind::Daniel);
    CHECK(ActiveKind(Kind::Daniel) == Kind::Daniel);
    CHECK(ActiveKind(Kind::Mochizuki) == Kind::Mochizuki);
    CHECK(ActiveKind(Kind::Off) == Kind::Off);
    PASS("kind_daniel010");
}
