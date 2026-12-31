"""Build the optional mode-specialized player and a byte-source-identical control."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def edit(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise ValueError(f"Unexpected source {path.name}")
    path.write_text(text.replace(old, new))


def specialize(vk):
    edit(vk/"gate.comp", "layout(push_constant)", """layout(constant_id=7) const int mode=0;
layout(push_constant)""")
    edit(vk/"gate.comp", "(p.stage==4 || p.stage==6), fused=(p.stage>=5)",
         "(mode==4 || mode==6), fused=(mode>=5)")
    edit(vk/"main.cpp", "d.init(half, model.version == 3);",
         "d.init(half, model.version == 3, 3 + int(layers) + 2 * int(fused));")
    edit(vk/"device.h", "void init(bool half, bool gate)", "void init(bool half, bool gate, int32_t mode)")
    for size in ("16", "32"):
        name = "gate"+size
        edit(vk/"device.h", f"pipeline({name}, sizeof({name}))",
             f"pipeline({name}, sizeof({name}), mode)")
    edit(vk/"device.h", "const unsigned char *source, size_t len)",
         "const unsigned char *source, size_t len, int32_t mode = 0)")
    edit(vk/"device.h", 'ci.stage.pName = "main";', '''ci.stage.pName = "main";
        VkSpecializationMapEntry entry{7, 0, sizeof(mode)};
        VkSpecializationInfo spec{1, &entry, sizeof(mode), &mode};
        if (mode != 0)
            ci.stage.pSpecializationInfo = &spec;''')


def prepare(root, out, flags):
    out.mkdir(parents=True)
    meta = {}
    for case in ["A", "B"]:
        target = out/case
        for src in [root/"CMakeLists.txt", root/"runtime/model.h", root/"runtime/cpu.cpp",
                    *(root/"runtime/vk").glob("*")]:
            if src.is_file() and not src.is_symlink():
                dest = target/src.relative_to(root)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dest)
        shader = target/"runtime/vk/gate.comp"
        if sha(shader) != "53eed02fd4832899f1a0a0d9e3de6bf68b2cd867305e96daea24a82583c1e87a":
            raise ValueError("Mismatched G2-F shader")
        if case == "B":
            specialize(shader.parent)
        sources = {str(p.relative_to(target)): sha(p) for p in target.rglob("*") if p.is_file()}
        build = target/"build"
        subprocess.run(["cmake", "-S",target, "-B",build, "-DCMAKE_BUILD_TYPE=Release",
                        "-DG2_VULKAN=ON", *flags], check=True)
        subprocess.run(["cmake","--build",build,"-j1"], check=True)
        vk = build/"runtime/vk"
        module = vk/"gate32.spv"
        subprocess.run(["spirv-val","--target-env","vulkan1.2",module], check=True)
        asm = subprocess.check_output(["spirv-dis",module], text=True)
        if ("SpecId 7" in asm) != (case == "B"):
            raise ValueError("Incorrect SPIR-V mode")
        meta[case] = dict(sources=sources, spv=sha(module), exe=sha(vk/"g2vk"),
                          cpu=sha(build/"g2cpu"), spec_id=7 if case == "B" else None)
    if meta["A"]["cpu"] != meta["B"]["cpu"]:
        raise ValueError("CPU player mismatch")
    with (out/"build.json").open("x") as f:
        json.dump(meta, f, indent=2)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3:])
