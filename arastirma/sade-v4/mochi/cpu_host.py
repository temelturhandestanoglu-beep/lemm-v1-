"""Build a separate, CPU-only test executable against a temporary core copy."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import json
import shutil
import subprocess
from pathlib import Path

import build as b

NRVK = "cef1a62db9c9988ddcf22ec7ebd0ea7119c5cd7dacca29cad35bea75b6c43211"
HOST = "3cdfa7193eca8f9b3d53e8d2593db829965fd4103b32a634732e2cf54a8a07c4"
GUARD = """    VkPhysicalDeviceDriverProperties drv{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES};
    sg.pNext=&drv;
    vkGetPhysicalDeviceProperties2(p,&props);
    if (props.properties.deviceType != VK_PHYSICAL_DEVICE_TYPE_CPU ||
        drv.driverID != VK_DRIVER_ID_MESA_LLVMPIPE)
        throw Unsupported("This research binary requires CPU llvmpipe");
    std::puts("CPU_ONLY llvmpipe shared DEVICE_LOCAL arenas; no GPU timings");"""


def once(s, old, new):
    b.check(s.count(old) == 1, "Unexpected source anchor " + old)
    return s.replace(old, new)


def stage(out):
    core = out / "core"
    source = b.SOURCES[0]
    b.check(b.sha(b.CORE / "nrvk.hpp") == NRVK and b.sha(source) == HOST, "Unexpected sources")
    shutil.copytree(b.CORE, core)
    header = core / "nrvk.hpp"
    header.write_text(once(header.read_text(),
        "host_visible ? 0 : VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT;",
        "0; // ONLY under trainedDevice CPU/llvmpipe guard. Keep DEVICE_LOCAL and staging copies."))
    s = once(source.read_text(), "    vkGetPhysicalDeviceProperties2(p,&props);", GUARD)
    s = once(s, "    vkGetPhysicalDeviceFeatures2(p,&f);", """    VkPhysicalDevicePipelineRobustnessFeaturesEXT pr{
        VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PIPELINE_ROBUSTNESS_FEATURES_EXT};
    w.pNext=&pr;
    vkGetPhysicalDeviceFeatures2(p,&f);
    if (!pr.pipelineRobustness) throw Unsupported("pipelineRobustness");""")
    s = once(s, "    di.enabledExtensionCount=1;\n    di.ppEnabledExtensionNames=&ext;",
             """    const char* exts[]={ext, VK_EXT_PIPELINE_ROBUSTNESS_EXTENSION_NAME};
    di.enabledExtensionCount=2;
    di.ppEnabledExtensionNames=exts;""")
    s = once(s, "    unsigned histories=0;", """    unsigned histories=0;
    const bool bare = std::getenv("MOCHI_BARE") != nullptr;
    std::printf("scene=%s\\n",bare?"bare":"stripe");""")
    s = once(s, "const bool stripe=x>=", "const bool stripe=!bare && x>=")
    s = once(s, "Sade V3 strength=", "Sade slot=3 strength=")
    (out / "trained.cpp").write_text(s)


def compile_cpu(base, out):
    b.check(not out.is_relative_to(b.REPO.resolve()), "Keep build outside checkout")
    out.mkdir(parents=True, exist_ok=False)
    stage(out)
    for header in b.HEADERS:
        shutil.copy2(base / header, out / header)
    args = [a.replace(str(b.CORE), str(out / "core")).replace(str(b.SOURCES[0]), str(out / "trained.cpp"))
            for a in b.compile_args(out)]
    ns = len(b.SOURCES)
    def unit(source):
        obj = out / (Path(source).stem + ".o")
        subprocess.run(args[:-ns] + ["-c", source, "-o", obj], check=True)
        return obj
    with ThreadPoolExecutor(3) as pool:
        objects = list(pool.map(unit, args[-ns:]))
    subprocess.run([args[0], *objects, "-pthread", "-ldl", "-l:libvulkan.so.1", "-o", out / "trained"], check=True)
    record = {"inputs": {"nrvk.hpp": NRVK, "trained.cpp": HOST},
              "generated": {f: b.sha(out / f) for f in ("core/nrvk.hpp", "trained.cpp", "trained")},
              "embedded": b.inspect_host(out)}
    (out / "cpu.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    compile_cpu(a.base.resolve(), a.out.resolve())
