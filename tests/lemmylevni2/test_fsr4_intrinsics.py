"""Run the production AMD factory method against a counting COM driver on a CPU."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


def factory_method():
    source = (ROOT / "OptiScaler/hooks/Amdxc64_Hooks.cpp").read_text(encoding="utf-8-sig")
    start = source.index("HRESULT STDMETHODCALLTYPE CreateInterface(", source.index("struct AmdExtD3DFactory "))
    return source[start:source.index("HRESULT __stdcall QueryInterface(", start)]


HARNESS = r"""
#include <cassert>
#include <iostream>

#undef linux
#define STDMETHODCALLTYPE
#define LOG_INFO(...)
#define __uuidof(name) name
#define SUCCEEDED(hr) ((hr) >= 0)
using IUnknown = void;
using REFIID = int;
using HRESULT = int;
constexpr int IAmdExtD3DShaderIntrinsics = 1, IAmdExtD3DDevice8 = 2;
constexpr HRESULT S_OK = 0, E_NOINTERFACE = -1, E_POINTER = -2;

struct AmdExtD3DDevice8 { int fsr4Support, realFsr4Support; };
struct AmdExtD3DShaderIntrinsics {
    bool driver = false;
    int releases = 0;
    void Release() { if (driver) ++releases; }
};
struct Amdxc64Hooks {
    static inline AmdExtD3DShaderIntrinsics* amdExtD3DShaderIntrinsics = nullptr;
    static inline AmdExtD3DShaderIntrinsics* o_amdExtD3DShaderIntrinsics = nullptr;
    static inline AmdExtD3DDevice8* amdExtD3DDevice8 = nullptr;
};
struct Factory {
    virtual HRESULT CreateInterface(IUnknown*, REFIID, void**) = 0;
};
struct Driver : Factory {
    AmdExtD3DShaderIntrinsics objects[400];
    int issued = 0, calls = 0;
    bool fail = false, empty = false;
    HRESULT CreateInterface(IUnknown* outer, REFIID id, void** out) override {
        ++calls;
        assert(outer == this);
        if (fail || id != IAmdExtD3DShaderIntrinsics)
            return E_NOINTERFACE;
        if (empty) {
            *out = nullptr;
            return S_OK;
        }
        assert(issued < 400);
        objects[issued].driver = true;
        *out = &objects[issued++];
        return S_OK;
    }
};
struct Hook : Factory {
    Factory* real = nullptr;
    bool linux = false, fsr4ForcedSupport = false;
    int fsr4Support = 0, realFsr4Support = 0;
    @METHOD@
};

int main() {
    Driver driver;
    Hook hook;
    hook.real = &driver;
    int mismatches = 0;
    for (int cycle = 0; cycle < 40; ++cycle) {
        AmdExtD3DShaderIntrinsics* acquired[10];
        for (auto& obj : acquired) {
            void* out = nullptr;
            assert(hook.CreateInterface(&driver, IAmdExtD3DShaderIntrinsics, &out) == S_OK && out);
            obj = static_cast<AmdExtD3DShaderIntrinsics*>(out);
            assert(driver.issued > 0);
            mismatches += obj != &driver.objects[driver.issued - 1];
        }
        for (auto* obj : acquired)
            obj->Release();
    }
    int outstanding = 0;
    for (auto& obj : driver.objects) {
        assert(obj.releases <= 1);
        outstanding += obj.releases == 0;
    }
    std::cout << "driver objects: " << driver.issued << ", outstanding: " << outstanding << std::endl;
    if (driver.issued != 400 || outstanding != 0 || mismatches != 0)
        return 1;

    auto fallback = [&] {
        void* out = &driver;
        assert(hook.CreateInterface(&driver, IAmdExtD3DShaderIntrinsics, &out) == S_OK);
        assert(out && out != &driver && !static_cast<AmdExtD3DShaderIntrinsics*>(out)->driver);
        static_cast<AmdExtD3DShaderIntrinsics*>(out)->Release();
    };
    hook.linux = true;
    fallback();
    assert(driver.calls == 400);
    hook.linux = false;
    driver.fail = true;
    fallback();
    driver.fail = false;
    driver.empty = true;
    fallback();
    assert(driver.calls == 402);
    hook.real = nullptr;
    fallback();
    void* out = nullptr;
    assert(hook.CreateInterface(&driver, 42, &out) == E_NOINTERFACE);
    hook.real = &driver;
    assert(hook.CreateInterface(&driver, 42, &out) == E_NOINTERFACE && driver.calls == 403);
    assert(hook.CreateInterface(&driver, IAmdExtD3DShaderIntrinsics, nullptr) == E_POINTER);
    delete Amdxc64Hooks::amdExtD3DShaderIntrinsics;
}
"""


class Fsr4DriverOwnership(unittest.TestCase):
    def test_return_every_driver_reference_to_the_caller(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "factory.cpp"
            exe = Path(tmp) / "factory.exe"
            src.write_text(HARNESS.replace("@METHOD@", factory_method()), encoding="utf-8")
            subprocess.run([os.environ.get("CXX", "g++"), "-std=c++17", "-Wall", "-Wextra",
                            str(src), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    unittest.main()
