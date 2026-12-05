// The F5 sources' evidence wrappers run each call once and hand its result back unchanged.
#include "common.h"
#include "legacy_motion/EvidenceShim.h"
int main()
{
    int calls = 0;
    CHECK(LmvEvidence::HResult(LmvEvidence::Site::FlowCreateRoot, [&] { ++calls; return 0x80004005L; }) == 0x80004005L);
    CHECK(LmvEvidence::HResult(LmvEvidence::Site::TrustCreateResource, [&] { ++calls; return 0L; },
                               LmvEvidence::Role(3)) == 0L);
    int value = 7;
    CHECK(LmvEvidence::Lookup(LmvEvidence::Site::FlowBytecode, [&] { ++calls; return &value; }) == &value);
    CHECK(LmvEvidence::Boolean(LmvEvidence::Site::F5SceneCut, [&] { ++calls; return 2; }) == true);
    CHECK(LmvEvidence::Boolean(LmvEvidence::Site::F5SceneCut, [&] { ++calls; return 0; }) == false);
    CHECK(calls == 5);
    PASS("f5_shim");
}
