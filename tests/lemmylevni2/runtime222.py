"""CPU/ABI probes. Optional OpenSR OpenFG paths check source, add ofg-pkg open-runtimes for the Windows stage."""
import hashlib
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2] / "OptiScaler"
SR = ROOT / "upscalers/opensr"
FG = ROOT / "framegen/openfg"
PINS = {"OpenSR": "2258f200663f26ff769cd42d044af2fd8c3b83c8", "OpenFG": "07fbee70d6a9ef66fa28d6396e1ac9fe7e1f769b"}
HEADERS = {"OpenSR": SR / "opensr_api.h", "OpenFG": FG / "openfg_api.h"}
DIGEST = {"OpenSR": "c7cc8dd6226b84dbc0b2677bc6ed214065211db20058e68364804c9845418d47",
          "OpenFG": "5b660b6f772c1ddf4729702f18c64e40db63c6046e2c6a95a36d8f8e32b2eb1a"}


def read(path):
    return path.read_text(encoding="utf-8-sig")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def section(code, start, end):
    offset = code.index(start)
    return code[offset:code.index(end, offset)]


def probe():
    dx = read(SR / "OpenSrFeature_Dx12.cpp")
    vk = read(SR / "OpenSrFeature_Vk.cpp")
    bridge = read(ROOT / "upscalers/IFeature_VkwDx12.cpp")
    ofg = read(FG / "OpenFG_Bridge.cpp")
    native = read(FG / "OpenFG_VkNative.cpp")
    multi = read(FG / "OpenFG_VkMulti.cpp")
    # Only mock the external interfaces. Use the product's model retry, usage, pool and teardown code.
    cpp = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <condition_variable>
#include <cstring>
#include <cstdio>
#include <mutex>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>
#define OPENSR_STATIC
#define OPENFG_STATIC
#include "opensr_api.h"
#include "openfg_api.h"
#define LOG_WARN(...)
#define LOG_ERROR(...)
using VkFormat = int;
constexpr VkFormat VK_FORMAT_A2R10G10B10_UNORM_PACK32=58, VK_FORMAT_A2B10G10R10_UNORM_PACK32=64;
using VkDevice = int;
using VkPhysicalDevice = int;
using VkImage = int;
using VkCommandPool = int;
using VkCommandBuffer = int;
struct VkQueueFamilyProperties { uint32_t queueFlags; };
struct VkImageCreateInfo { VkFormat format; uint32_t mipLevels, arrayLayers, usage; struct {uint32_t width,height;} extent; };
constexpr uint32_t VK_QUEUE_COMPUTE_BIT=2, VK_FORMAT_UNDEFINED=0, VK_NULL_HANDLE=0;
""" + section(dx, "int32_t Create(const OsrApi&", "const OsrApi2* Api2") + section(
        bridge, "static VkFormat SharedFormat", "void IFeature_VkwDx12::ResourceBarrier") + section(
        vk, "struct TrackedDevice", "template<typename T>") + section(vk, "bool CanCompute", "bool Luid") + section(
        vk, "uint32_t ImageUsage(", "bool VkWanted()") + section(vk, "void ForgetVkDevice(", "void TrackDevice(") + r"""
struct OfgContext { int releases = 0; };
namespace fg {
""" + section(ofg, "enum class Phase", "bool s_loadTried") + section(
        ofg, "constexpr uint32_t HudlessSteady", "HudlessHistory s_hudless") + section(
        ofg, "struct VkSide", "std::atomic<bool> s_vkUsed") + r"""
void s_destroyNow(OfgContext* c) { ++c->releases; }
""" + section(ofg, "static void ClearVk()", "} // namespace OpenFG") + r"""
void lifetime() {
    OfgContext a{}, b{};
    s_vk.ctx=&a; s_vk.retired=&b; s_vk.device=1; s_vkDevice=1;
    ForgetVkDevice(2);
    assert(!a.releases && !b.releases && s_vkDevice==1);
    s_buildingDevice=1;
    std::thread teardown([]{ForgetVkDevice(1);});
    while (s_vkDevice.load()) std::this_thread::yield();
    {
        std::lock_guard lock(s_mutex);
        assert(a.releases==1 && b.releases==1 && s_vkBuildId==1);
        s_buildingDevice=0;
        s_buildFinished.notify_all();
    }
    teardown.join();
    ShutdownVk();
    assert(a.releases==1 && b.releases==1);
}
}
namespace gpu {
using VkFence=int;
int status, destroyed;
constexpr int VK_TRUE=1, VK_SUCCESS=0;
int vkWaitForFences(int, unsigned, const VkFence*, int, uint64_t) { return status; }
void vkDestroyImageView(int, int, void*) { ++destroyed; }
void vkDestroySemaphore(int, int, void*) { ++destroyed; }
int s_device=1, s_fence=2, s_swapchain=3;
bool s_pending=true, s_usable=true;
std::vector<int> s_views{1,2}, s_done{3,4}, s_images{1,2};
""" + section(native, "bool Settle()", "// Caller holds s_mutex: views") + r"""
std::mutex s_mutex;
bool s_hasCurrent=true, s_on=true;
unsigned s_currentPresented=1, s_currentEntries[]={0};
struct { unsigned slot=0; } s_current;
struct { int copyFence=1, ownFence=2, own=3; } s_ring[1];
struct { bool busy=true; } s_slots[1];
""" + section(multi, "bool FinishCurrent()", "// Presenter thread: one of our frames") + r"""
void lifetime() {
    for (int i=0;i<1000;i++) {
        status=(i%2)?2:-4; // timeout, device lost
        assert(!ReleaseSwapchain() && destroyed==0);
        assert(s_pending && s_usable && s_swapchain && !s_views.empty() && !s_done.empty());
        assert(!FinishCurrent() && s_hasCurrent && s_slots[0].busy && !s_on);
    }
    status=VK_SUCCESS;
    assert(ReleaseSwapchain() && destroyed==4 && !s_pending && !s_swapchain);
    assert(ReleaseSwapchain() && destroyed==4);
    assert(FinishCurrent() && !s_hasCurrent && !s_slots[0].busy);
}
}
std::string reason;
int attempts;
int32_t first, second;
bool returnNull;
int32_t mockCreate(const OsrCreateInfo* i, void** ctx) {
    if (attempts) assert(i->preset==OSR_PRESET_K);
    int32_t rc=attempts++ ? second : first;
    if (!rc && !returnNull) *ctx=&attempts;
    return rc;
}
int main() {
    OsrApi api{}; api.Create=mockCreate;
    api.GetLastError=[](char* out, uint32_t size)->int32_t{std::snprintf(out,size,"%s",reason.c_str());return OSR_OK;};
    const std::string prefix="nvngx_dlss.dll: the weights of 310.9.16 were not found in this file: ";
    for (uint32_t model : {OSR_PRESET_L,OSR_PRESET_M}) {
        std::string missing=prefix+"none of the preset "+(model==OSR_PRESET_L?"L":"M")+" tensors";
        auto request=[&](std::string error, int32_t rc, int32_t k, int count, bool ok, bool nullContext=false) {
            reason=error; attempts=0; first=rc; second=k; returnNull=nullContext;
            OsrCreateInfo i{}; i.preset=model;
            void* ctx=nullptr;
            auto result=Create(api,i,&ctx);
            assert(attempts==count && (result==OSR_OK && ctx)==ok);
            assert(i.preset == (ok && count==2 ? OSR_PRESET_K : model));
        };
        request("file missing",OSR_FAILED,OSR_OK,1,false);
        request("unknown version",OSR_UNSUPPORTED,OSR_OK,1,false);
        request("not a mapped version",OSR_FAILED,OSR_OK,1,false);
        request("out of memory",OSR_FAILED,OSR_OK,1,false);
        request(missing,OSR_DEVICE_LOST,OSR_OK,1,false);
        request(missing,OSR_FAILED,OSR_FAILED,2,false);
        request(missing,OSR_FAILED,OSR_OK,2,false,true);
        request(missing,OSR_FAILED,OSR_OK,2,true);
        request(prefix+"the noise table",OSR_FAILED,OSR_OK,2,true);
        request("",OSR_OK,OSR_OK,1,true); // repaired
    }
    for (int format:{58,64}) {
        const auto shared=SharedFormat(format);
        assert(shared==64);
        for (unsigned alpha=0;alpha<4;++alpha)
        for (unsigned r:{0u,123u,1023u}) for (unsigned b:{0u,456u,1023u}) {
            auto pack=[&](int f){return alpha<<30 | (f==58?r:b)<<20 | 512<<10 | (f==58?b:r);};
            unsigned dx=pack(shared);
            assert((dx&1023)==r && ((dx>>20)&1023)==b && dx>>30==alpha);
            if (format==58 && r!=b) assert(pack(format)!=dx);
        }
    }
    assert(SharedFormat(97)==97);
    auto& d=s_devices[1]; d.sr=true;
    d.images[3]={58,2,2,4,{512,256}};
    s_devices[2].images[3]={58,1,1,8,{512,256}};
    assert(ImageUsage(1,3,58,256,128,1,1)==4 && ImageUsage(2,3,58,512,256,0,0)==8);
    assert(!ImageUsage(1,3,58,257,128,1,1) && !ImageUsage(1,3,58,256,128,1,2));
    assert(!ImageUsage(1,3,64,512,256,0,0) && !ImageUsage(1,3,58,1,1,32,0));
    d.properties={{4},{2}}; d.pools[7]=11; d.families[11]=0;
    assert(!CanCompute(1,7)); d.families[11]=1; assert(CanCompute(1,7));
    d.families[11]=2; assert(!CanCompute(1,7));
    ForgetVkDevice(1);
    assert(!ImageUsage(1,3,58,1,1,0,0) && !CanCompute(1,7));
    fg::lifetime();
    gpu::lifetime();
    puts("PASS C++ model retry, 10-bit patterns, device/pool ownership and 1000 refused GPU releases");
}
"""
    with tempfile.TemporaryDirectory() as temp:
        exe = Path(temp) / "runtime222"
        flags = ["-fsanitize=address,undefined", "-no-pie"] if os.getenv("SANITIZE") else []
        subprocess.run([os.getenv("CXX", "g++"), "-std=c++20", "-pthread", *flags, "-I", SR, "-I", FG,
                        "-x", "c++", "-", "-o", exe], input=cpp, text=True, check=True)
        subprocess.run([exe], timeout=30, check=True)


def edges():
    # CPU mirror of model_rrl.cpp, not a neural/GPU evaluation. The previous shifted decoder could
    # skip the last neighbour window. Mark all tokens read by the next block, including its guard.
    missed = cases = pixels = 0
    for ow, oh in ((2560,1440), (1920,1080), (3840,2160), (2559,1437), (1919,1079), (3441,1441)):
        for model in ("L", "M"):
            for rw, rh in ((ow//2,oh//2), ((ow*2+2)//3,(oh*2+2)//3), (ow,oh), (ow//2-1,oh//2-3)):
                for scale in (1, 2, 4, 8):
                    aligned = ((rw+31)//32)*32//scale
                    needed = (rw+scale-1)//scale
                    for shift in (0,2):
                        total = (aligned+shift+3)//4
                        old = min(total, (needed+shift+3)//4)
                        new = min(total, (needed+3*shift+3)//4)
                        right = min(aligned, needed+2*shift)
                        assert (new*4-shift) >= right
                        missed += (old*4-shift) < right
                        cases += 1
                # A larger allocation, a nonzero subrect and a sentinel around all four sides.
                x, y, pitch = 5, 3, ow+19
                mask = bytearray(pitch*(y+oh+7))
                for by in range((oh+15)//16):
                    for row in range(by*16, min(oh, (by+1)*16)):
                        offset = (row+y)*pitch+x
                        n = min(ow, 16*((ow+15)//16))
                        mask[offset:offset+n] = b'\1'*n
                assert mask.count(1) == ow*oh
                assert mask[(y+oh-1)*pitch+x:(y+oh-1)*pitch+x+ow] == b'\1'*ow
                assert mask[y*pitch+x+ow-1:(y+oh)*pitch:pitch] == b'\1'*oh
                assert mask[:y*pitch].count(1)==mask[(y+oh)*pitch:].count(1)==0
                pixels += ow*oh
    assert missed
    print(f"PASS CPU L/M coverage {cases} windows, old omissions {missed}, new 0, {pixels} output pixels")


def drivers():
    # Simulated PAL notes only. Neither a driver version string nor a marketing name identifies the object ABI.
    def route(note):
        valid = len(note) == 3 and note[0] == 0x92 and note[1] == 3 and note[2] <= 6
        return ("fast", "fast") if valid else ("safe", "off")
    for driver in ("26.11.2", "27.1.1", "unknown"):
        assert route((0x92,3,6)) == ("fast","fast"), driver
        for bad in ((), (0x92,3), (0x92,3,7), (0x92,4,0), (0x91,3,6)):
            assert route(bad) == ("safe","off"), driver
    for host in (SR/"OpenSrFeature_Dx12.cpp", FG/"OpenFG_Bridge.cpp"):
        load = section(read(host), "bool Load()", "LoadLibraryExW(")
        assert 'GetEnvironmentVariableA("OPENNR_DRIVER_PATH"' in load and 'std::strcmp(driverPath, "trust")' in load
    mochizuki = read(ROOT/"dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp")
    retry = mochizuki.index("nr::binary::disable(")
    assert "std::make_unique<ProductRuntime>" in mochizuki[retry:]
    print("PASS simulated PAL notes, no trust override, Mochizuki retry path present")


def hud():
    # The alpha of a copy may occupy the high two bits or a half in the second dword.
    for n in range(4):
        alpha = n/3
        rgb10 = (n << 30) | 0x37fff002
        rgba16 = struct.pack("<eeee", 1, 0, 12, alpha)
        assert (rgb10 >> 30)/3 == alpha
        assert abs(struct.unpack_from("<e", rgba16, 6)[0]-alpha) < .00025
    # OpenFG blend_lite.comp and hdr.glsl, high-light branch (all inputs at or above paper white).
    knee, gain = 0.85, 2.4885
    def decode(e):
        u = min((e-knee)/(1-knee), .999)
        return 1 + (1/(1-u)-1)/gain
    def encode(y):
        return knee+(1-knee)*(1-1/(1+(max(1,y)-1)*gain))
    def half(n):
        return struct.unpack("<e", struct.pack("<e", n))[0]
    for quantize in (lambda n: round(n*1023)/1023, half):
        for hdr in (False, True):
            background, value, clean = map(quantize, (.96,.94,.89))
            for alpha in (0,1/3,2/3,1):
                old = min(1, background+(value-clean)*(1-alpha))
                linear = decode(background)+(1-alpha)*(decode(value)-decode(clean))
                new = min(old, encode(linear)) if hdr and old > knee else old
                assert new <= old and (hdr or new == old)
                if hdr and alpha < 1:
                    assert new < old and abs(decode(new)-linear) < 1e-8
                if alpha == 1:
                    assert abs(new-background) < 1e-8
    print("PASS CPU HDR highlight cap, SDR unchanged, alpha and RGB10/FP16")


def source_checks(sr, fg):
    for name, folder in (("OpenSR", sr), ("OpenFG", fg)):
        revision = subprocess.check_output(["git", "-C", folder, "rev-parse", "HEAD"], text=True).strip()
        assert revision == PINS[name], revision
        assert read(folder/"runtime/include"/HEADERS[name].name) == read(HEADERS[name])
        pal = read(folder/"runtime/src/d3d12.cpp")
        assert 'amdpal.version' in pal and ' > 6 && !driver_path("trust")' in pal
        assert '!= 0x92' in pal and ' + 1] != 3' in pal
    rrl = read(sr/"runtime/src/model_rrl.cpp")
    assert "(need(w, true) + 3 * sx + 3) / 4" in rrl
    assert "gdiv(c.ow, 16), gdiv(c.oh, 16)" in rrl
    assert "knee_enc(knee_dec(bbn[c])" in read(fg/"gpu_fg/shaders/blend_lite.comp")
    for file in ("downsample_tex.comp", "downsample4_tex.comp"):
        shader = read(fg/"gpu_fg/shaders"/file)
        assert "ui_alpha(" in shader and "unpackHalf2x16" in shader and ">> 30" in shader
    assert "KN = 0.85, KG = 2.4885" in read(fg/"gpu_fg/shaders/hdr.glsl")
    api = read(sr/"runtime/src/runtime.cpp")
    assert "load_k_blob(dlss" in api and 'catch (const ElfRefused& e)' in api and "c->safe = refused;" in api
    assert 'const uint32_t mach = gpu->mach()' in read(fg/"runtime/src/runtime.cpp")
    print("PASS upstream revisions, ABI headers, dispatch, HUD, AMD PAL and safe fallback sources")


def exports(data):
    # PE32+ names. The SDK-only runner need not have a Vulkan loader or the target GPU.
    word = lambda p: struct.unpack_from("<H", data, p)[0]
    dword = lambda p: struct.unpack_from("<I", data, p)[0]
    pe = dword(60)
    assert data[:2] == b"MZ" and data[pe:pe+4] == b"PE\0\0"
    assert word(pe+4) == 0x8664 and word(pe+24) == 0x20b
    sections = pe+24+word(pe+20)
    def offset(rva):
        for index in range(word(pe+6)):
            s = sections+index*40
            delta = rva-dword(s+12)
            if 0 <= delta < dword(s+16):
                return delta+dword(s+20)
        raise AssertionError("export outside section")
    table = offset(dword(pe+24+112))
    names = offset(dword(table+32))
    result = set()
    for i in range(dword(table+24)):
        p = offset(dword(names+i*4))
        result.add(data[p:data.index(0,p)].decode("ascii"))
    return result


def inventory(folder):
    return {p.relative_to(folder).as_posix(): sha(p.read_bytes()) for p in folder.rglob("*") if p.is_file()}


def compare(expected, actual):
    errors = sorted(k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k))
    if errors:
        raise ValueError(f"source/stage mismatch {errors}")


def abi_probes(sr, fg):
    import ctypes as ct

    class Api(ct.Structure):
        _fields_ = [("version", ct.c_uint32), ("fn", ct.c_void_p * 8)]

    fg.OfgGetAbiVersion.restype = ct.c_uint32
    fg.OfgGetAbiVersion.argtypes = []
    assert fg.OfgGetAbiVersion() == 2
    sr.OsrGetApi.restype = ct.c_int32
    sr.OsrGetApi.argtypes = [ct.c_uint32, ct.POINTER(Api)]
    for abi, count in ((1, 6), (2, 8)):
        table = Api()
        assert sr.OsrGetApi(abi, ct.byref(table)) == 0 and table.version == abi
        assert all(table.fn[:count]) and not any(table.fn[count:])
    assert sr.OsrGetApi(0, ct.byref(Api())) == -2
    print("PASS loaded OpenFG ABI 2 and OpenSR ABI 1/2, incomplete and invalid table checks")


def check_build(sr, fg, out):
    import ctypes as ct

    # The CMake generator and tools are read from both build trees, independent of the YAML labels.
    sdk = Path(os.environ["VULKAN_SDK"])
    toolchain = None
    for build in (sr/"out/rt/build", fg/"runtime/build"):
        cache = dict(re.findall(r"^(\w+):\w+=(.*)$", read(build/"CMakeCache.txt"), re.M))
        assert cache["CMAKE_GENERATOR"] == "Visual Studio 17 2022" and cache["CMAKE_GENERATOR_PLATFORM"] == "x64"
        compiler = Path(cache["GLSLANG"])
        assert compiler.samefile(sdk/"Bin/glslangValidator.exe")
        versions = tuple(cache[k] for k in ("CMAKE_CACHE_MAJOR_VERSION", "CMAKE_CACHE_MINOR_VERSION",
                                            "CMAKE_CACHE_PATCH_VERSION"))
        identity = (versions, sha(compiler.read_bytes()), sha(Path(cache["Vulkan_LIBRARY"]).read_bytes()))
        assert toolchain is None or identity == toolchain
        toolchain = identity
    print("PASS x64 VS 2022, SDK", sdk, "CMake, glslang and Vulkan library", toolchain)
    print(subprocess.check_output([compiler, "--version"], text=True).splitlines()[0])

    # Never copy a loader into the package. An SDK-only host may lack a Vulkan runtime.
    loader = next((file for file in (Path(os.environ["SystemRoot"])/"System32/vulkan-1.dll",
                                     sdk/"Bin/vulkan-1.dll", sdk/"runtime/x64/vulkan-1.dll") if file.is_file()), None)
    if loader is None:
        raise RuntimeError("Vulkan loader required for dynamic ABI verification")
    vulkan = ct.WinDLL(str(loader))
    abi_probes(ct.CDLL(str(out/"OpenSrRuntime.dll")), ct.CDLL(str(out/"OpenFgRuntime.dll")))


def stage(sr, fg, kernels, out):
    expected = {}
    for name, folder, dll, shader_root in (
        ("OpenSR", sr, sr/"out/rt/build/stage/OpenSrRuntime.dll", sr/"out/rt/build/stage/opensr"),
        ("OpenFG", fg, fg/"runtime/build/stage/OpenFgRuntime.dll", kernels/"openfg")
    ):
        expected[dll.name] = sha(dll.read_bytes())
        required = {"OsrGetApi"} if name == "OpenSR" else set(re.findall(
            r"^OFG_API \w+ (Ofg\w+)\(", read(HEADERS[name]), re.M))
        assert required and not required-exports(dll.read_bytes()), required
        shader_files = inventory(shader_root)
        assert shader_files and not any("nvngx" in p.lower() or p.lower().endswith(".dll") for p in shader_files)
        expected.update({f"{name.lower()}/{p}": digest for p,digest in shader_files.items()})
        for f in ("LICENSE", "THIRD_PARTY.md", "THEAUTOMATIC-PERMISSION.md", "MIT-PERMISSION.md"):
            dest = f+".txt" if f=="LICENSE" else f
            expected[f"Licenses/{name}_{dest}"] = sha((folder/f).read_bytes())
    expected["Licenses/OpenSR_runtime_THIRD_PARTY.md"] = sha((sr/"runtime/THIRD_PARTY.md").read_bytes())
    expected["Licenses/OpenFG_OpenSR_KAYNAK.txt"] = sha(f"OpenFG {PINS['OpenFG']}\nOpenSR {PINS['OpenSR']}\n".encode())
    actual = inventory(out)
    compare(expected, actual)
    approved = dict(line.split("\t") for line in read(Path(__file__).with_name("kernels222.tsv")).splitlines())
    assert len(approved) == 25
    compare(approved, {name: actual[name] for name in approved})
    for variant in ("", "ldr_", "mvhi_", "mvhi_ldr_"):
        assert f"opensr/hl_input_{variant}t_v.spv" in actual
    # Real hashes from Lemmylevni 2.1.21. The kernels selected here changed their arithmetic or push constants.
    previous = {
        "OpenSrRuntime.dll": "377a941d43cce488271e59564d40b903876cfe45ce902564f40838cf55df9dfa",
        "OpenFgRuntime.dll": "dd2647ff45cc08bdd0103561c196a4a7154eb16d30aabf401ae9ecd9be3989ae",
        "opensr/rrl_feat_f8_b0x_tv.spv": "606624ddae78e02289db335e32625b67e1364962e36e8d4fe63192f080b3fc0e",
        "openfg/blend_lite.spv": "39d4f2cf90a386169fe8c65825e82a1f64c9a7d2488cee94c0d138d5a8b9963b",
    }
    for f, old_hash in previous.items():
        assert actual[f] != old_hash, f"stale build output {f}"
        damaged = bytearray((out/f).read_bytes())
        damaged[-1] ^= 1
        for replacement in (old_hash, sha(damaged)):
            try:
                compare(expected, actual | {f:replacement})
            except ValueError as err:
                assert f in str(err)
            else:
                raise AssertionError(f"mixed binary accepted {f}")
    if os.name == "nt":
        check_build(sr, fg, out)
    print(f"PASS stage {len(actual)} hashes, PE exports, licenses, 4 old and 4 damaged binary rejections")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (1,3,5):
        raise SystemExit("python -B runtime222.py [OpenSR OpenFG [ofg-pkg open-runtimes]]")
    for name, path in HEADERS.items():
        assert sha(read(path).encode()) == DIGEST[name]
    if len(sys.argv) == 1:
        probe()
    else:
        paths = list(map(Path, sys.argv[1:]))
        source_checks(*paths[:2])
        if len(paths) == 4:
            stage(*paths)
    edges()
    hud()
    drivers()
