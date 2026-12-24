"""Run the three DX11 hooks' post-call code with optional output combinations."""
import os
from pathlib import Path
import subprocess
import tempfile


def main():
    root = Path(__file__).resolve().parents[1]
    src = (root / "OptiScaler/hooks/D3D11_Hooks.cpp").read_text(encoding="utf-8-sig")
    # The device lists as they are in State.h, behind their own lock
    state = (root / "OptiScaler/State.h").read_text(encoding="utf-8-sig")
    lists = state[state.index("    void AddD3D12Device(ID3D12Device* device)"):]
    lists = lists[:lists.index("std::mutex _devicesMutex;") + len("std::mutex _devicesMutex;")].replace("private:", "public:")
    parts = [r"""
#include <algorithm>
#include <cassert>
#include <mutex>
#include <vector>
#define LOG_INFO(...)
#define LOG_FUNC_RESULT(...)
constexpr int S_OK = 0;
struct ID3D11Device {};
struct ID3D12Device {};
struct State {
    ID3D11Device *currentD3D12Device = nullptr;
""" + lists + r"""
    static State& Instance() { static State s; return s; }
};
int captured;
void HookToDeviceLocal(ID3D11Device* p) { assert(p); ++captured; }
"""]
    for entry in ("On12CreateDevice", "CreateDevice", "CreateDeviceAndSwapChain"):
        start = src.index("static HRESULT hkD3D11" + entry + "(")
        end = src.index("\n}", start)
        code = src[start:end]
        # Exercise the actual post-call branches. Swapchain wrapping has no work
        # on this device-only probe, which supplies neither a descriptor nor a chain.
        code = code[code.index("    if (result == S_OK"):]
        if entry == "CreateDeviceAndSwapChain":
            code = (code[:code.index("    if (result == S_OK && pSwapChainDesc")] +
                    code[code.rindex("    if (result == S_OK && ppDevice"):])
        parts.append(f"int {entry}(int result, ID3D11Device** ppDevice, bool rtss) {{\n" + code + "\n}")
    parts.append(r"""
int main(int argc, char** argv) {
    auto entry = argv[1][0] == '0' ? On12CreateDevice :
                 argv[1][0] == '1' ? CreateDevice : CreateDeviceAndSwapChain;
    ID3D11Device device, *valid = &device, *empty = nullptr;
    auto& state = State::Instance();
    for (int result : {-1, S_OK})
        for (auto out : {static_cast<ID3D11Device**>(nullptr), &empty, &valid})
            for (bool rtss : {false, true})
                for (bool dx12 : {false, true}) {
                    state.currentD3D12Device = dx12 ? &device : nullptr;
                    captured = 0;
                    state._d3d11Devices.clear();
                    assert(entry(result, out, rtss) == result);
                    const bool have = result == S_OK && out == &valid;
                    assert(state._d3d11Devices.size() == unsigned(have) && state._d3d12Devices.empty());
                    if (have) assert(state._d3d11Devices.front() == &device);
                    assert(state.IsD3D11Device(&device) == have);
                    assert(state.LastD3D11Device() == (have ? &device : nullptr));
                    assert(captured == int(have && !dx12 && !(rtss && entry == On12CreateDevice)));
                }
}
""")
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "optional-device"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", "-x", "c++", "-", "-o", exe],
                       input="\n".join(parts), text=True, check=True)
        failed = []
        for i, name in enumerate(("D3D11On12CreateDevice", "D3D11CreateDevice", "D3D11CreateDeviceAndSwapChain")):
            if subprocess.run([exe, str(i)]).returncode:
                failed.append(name)
        if failed:
            raise SystemExit("Failed: " + ", ".join(failed))
        print("PASS 3 DX11 entry points x 24 optional-device cases")


if __name__ == "__main__":
    main()
