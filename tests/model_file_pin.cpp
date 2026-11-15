#include "../third_party/mochizuki/windows/src/core/nr_model_identity.hpp"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
int main(int argc,char** argv)
{
    assert(argc==2);const auto dir=std::filesystem::path(argv[1]);std::filesystem::create_directories(dir);
    const auto path=dir/std::filesystem::path(u8"Türkçe [model].bin");
    {std::ofstream f(path,std::ios::binary);f<<"abc";}
    nr::identity::FilePin pin(path);
    assert(pin.bytes()==3&&pin.sha256()=="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
#ifndef _WIN32
    assert(!pin.protected_read()); // a POSIX read alone does not deny another writer
#endif
    nr::identity::FilePin missing(dir/"missing.bin");assert(missing.sha256().empty()&&!missing.protected_read());
    const auto empty=dir/"empty.bin";{std::ofstream f(empty);}
    nr::identity::FilePin zero(empty);assert(zero.sha256().empty()); // a model cannot be empty
    std::string many(131077,'x');const auto big=dir/"large.bin";{std::ofstream f(big,std::ios::binary);f<<many;}
    nr::identity::FilePin streamed(big);
    assert(streamed.sha256()==nr::experimental::sha256_hex(reinterpret_cast<const uint8_t*>(many.data()),many.size()));
    assert(streamed.bytes()==many.size());
    std::cout<<"PASS streamed model SHA-256, multiple blocks, Unicode path, missing/empty failure and read-protection provenance\n";
}
