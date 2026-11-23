// Two real local DLLs expose distinct identities without loading a GPU or vendor host.
extern "C" __declspec(dllexport) int NrCarrierTestIdentity() { return TEST_DLL_ID; }
