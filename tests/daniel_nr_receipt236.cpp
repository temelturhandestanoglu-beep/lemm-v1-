#include <dlssnr/backend/NrFrameReceipt.h>
#include <cassert>
#include <limits>
using namespace DlssNr::Backend;
int main()
{
    NrFrameReceipt receipt;
    receipt.cookie=42; receipt.contextGeneration=7; receipt.listIdentity=13; receipt.queueIdentity=19;
    receipt.ReturnedDispatch(0);receipt.sourceSubstituted=receipt.copyRecorded=true;
    auto unbound = receipt; unbound.contextGeneration=0; assert(!unbound.HasPublicOutput());
    assert(receipt.HasPublicOutput());
    assert(receipt.Matches(42,7,13,19));
    assert(!receipt.Matches(41,7,13,19) && !receipt.Matches(42,6,13,19));
    assert(!receipt.Matches(42,7,12,19) && !receipt.Matches(42,7,13,18));
    receipt.mustDiscard=true; assert(!receipt.HasPublicOutput());
    receipt.mustDiscard=false; receipt.apiAccepted=false; assert(!receipt.HasPublicOutput());
    receipt.apiAccepted=true; receipt.sourceSubstituted=false; assert(!receipt.HasPublicOutput());
    receipt.sourceSubstituted=true; receipt.copyRecorded=false; assert(!receipt.HasPublicOutput());
    receipt.fenceValue=11;
    assert(!receipt.CoveredBy(11));
    receipt.queueSubmitted=true;
    assert(!receipt.CoveredBy(10) && receipt.CoveredBy(11));
    assert(!receipt.CoveredBy(std::numeric_limits<std::uint64_t>::max()));
    receipt.fenceValue=0; assert(!receipt.CoveredBy(11));
}
