#include "../OptiScaler/dlssnr/backend/NrCheckedAsset.h"
#include <cassert>
#include <iostream>
using DlssNr::Backend::CheckedAsset;
int main(){
 const std::string sha="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";
 fake::files["asset.bin"]="abc";
 {CheckedAsset a;assert(a.Open("asset.bin",3,sha));assert(fake::handles==1);assert(!a.Open("asset.bin",3,sha));}
 assert(fake::handles==0);
 {CheckedAsset a;assert(!a.Open("missing.bin",3,sha));}
 {CheckedAsset a;assert(!a.Open("asset.bin",4,sha));}
 {CheckedAsset a;assert(!a.Open("asset.bin",3,std::string(64,'0')));}
 for(int failure=1;failure<=4;++failure){crypto_fixture::failure=failure;{CheckedAsset a;assert(!a.Open("asset.bin",3,sha));}
  assert(fake::handles==0&&crypto_fixture::algorithms==0&&crypto_fixture::hashes==0);}
 crypto_fixture::failure=0;fake::files["asset.bin"]="abd";
 {CheckedAsset a;assert(!a.Open("asset.bin",3,sha));}
 assert(fake::handles==0&&crypto_fixture::algorithms==0&&crypto_fixture::hashes==0);
 std::cout<<"Production CheckedAsset: real SHA-256 known answer, changed bytes/size/missing and four crypto failure cleanup paths PASS (Win32/bcrypt fixture)\n";
}
