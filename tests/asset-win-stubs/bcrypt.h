#pragma once
// Windows bcrypt API fixture backed by real OpenSSL SHA-256 on Linux.
#include <openssl/sha.h>
using BCRYPT_ALG_HANDLE=int*;using BCRYPT_HASH_HANDLE=SHA256_CTX*;
inline constexpr const wchar_t* BCRYPT_SHA256_ALGORITHM=L"SHA256";
namespace crypto_fixture { inline int failure=0, algorithms=0, hashes=0; }
inline int BCryptOpenAlgorithmProvider(BCRYPT_ALG_HANDLE* a,const wchar_t*,void*,int){if(crypto_fixture::failure==1)return -1;*a=new int;++crypto_fixture::algorithms;return 0;}
inline int BCryptCreateHash(BCRYPT_ALG_HANDLE,BCRYPT_HASH_HANDLE* h,void*,int,void*,int,int){if(crypto_fixture::failure==2)return -1;*h=new SHA256_CTX;++crypto_fixture::hashes;return SHA256_Init(*h)==1?0:-1;}
inline int BCryptHashData(BCRYPT_HASH_HANDLE h,unsigned char* b,unsigned long n,int){if(crypto_fixture::failure==3)return -1;return SHA256_Update(h,b,n)==1?0:-1;}
inline int BCryptFinishHash(BCRYPT_HASH_HANDLE h,unsigned char* out,int,int){if(crypto_fixture::failure==4)return -1;return SHA256_Final(out,h)==1?0:-1;}
inline int BCryptDestroyHash(BCRYPT_HASH_HANDLE h){delete h;--crypto_fixture::hashes;return 0;}
inline int BCryptCloseAlgorithmProvider(BCRYPT_ALG_HANDLE a,int){delete a;--crypto_fixture::algorithms;return 0;}
