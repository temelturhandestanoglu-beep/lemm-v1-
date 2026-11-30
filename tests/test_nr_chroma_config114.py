#!/usr/bin/env python3
"""Run C4's real Config conversion/persistence and DX12 constant statements on CPU.

The fixture extracts CustomOptional, readFloat/isFloat, the Config statements,
Constants, the Record entry validation/initializer and root upload statements
without replacing their algorithms. SimpleIni is real; D3D command recording is
a capture boundary. A separate parsed-optional boundary forces NaN/Inf through
the real Config statement even when the host's standard-library parser rejects
their textual form. Windows, D3D, hardware GPU and games are not executed.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

CONFIG_CASES = ("missing", "low", "high", "zero", "one", "half", "nan", "inf", "negative-inf",
                "invalid", "overflow", "roundtrip", "parsed-nan", "parsed-inf", "parsed-negative-inf",
                "parsed-low", "parsed-high", "parsed-half")
DX12_CASES = ("layout", "root", "upload", "default", "zero", "one", "half", "quarter",
              "low", "high", "nan", "inf", "negative-inf")
PATHS = ("OptiScaler/Config.h", "OptiScaler/Config.cpp", "OptiScaler/dlssnr/amd/NrColourGuardDx12.h")


def block(text, marker):
    start = text.index(marker)
    opening = text.index("{", start)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


CONFIG_FIXTURE = r'''
#include <algorithm>
#include <cmath>
#include <concepts>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <limits>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#define SI_NO_CONVERSION
#include "SimpleIni.h"
// @@OPTIONAL@@
// @@IS_FLOAT@@
// @@GET_FLOAT@@
struct Config {
    // @@DECLARATION@@
    CSimpleIniA ini;
    static Config* Instance(){static Config c;return &c;}
    std::optional<std::string> readString(std::string section,std::string key){
        const char* text=ini.GetValue(section.c_str(),key.c_str(),nullptr);
        if(!text || std::string(text)=="auto")return std::nullopt;
        return std::string(text);
    }
    std::optional<float> readFloat(std::string section,std::string key);
    void Load(const std::string& text){
        ini.Reset();ini.LoadData(text.c_str());
        // @@READ@@
    }
    void ReadParsed(std::optional<float> parsed){
        // Only the parser's returned optional is controlled in these extra cases.
        // The exact production selection/finite/clamp statement remains below.
        const auto readFloat=[&](const char*,const char*){return parsed;};
        // @@READ@@
    }
    std::string Save(){
        // @@SAVE@@
        std::string text;ini.Save(text);return text;
    }
};
// @@READ_FLOAT@@
static void require(bool ok,const char* text){if(!ok)throw std::runtime_error(text);}
int main(int argc,char** argv){
    float expected=0.f;std::string saved;const std::string name=argc>1?argv[1]:"";
    auto& config=*Config::Instance();
    try{
        if(name.rfind("parsed-",0)==0){
            float parsed=0.f;
            if(name=="parsed-nan")parsed=std::numeric_limits<float>::quiet_NaN();
            else if(name=="parsed-inf")parsed=std::numeric_limits<float>::infinity();
            else if(name=="parsed-negative-inf")parsed=-std::numeric_limits<float>::infinity();
            else if(name=="parsed-low")parsed=-.25f;
            else if(name=="parsed-high"){parsed=1.25f;expected=1.f;}
            else if(name=="parsed-half"){parsed=.5f;expected=.5f;}
            else throw std::runtime_error("unknown parsed case");
            config.ReadParsed(parsed);
        }else{
            std::string value;
            if(name=="missing"){}
            else if(name=="low")value="-0.25";
            else if(name=="high"){value="1.25";expected=1.f;}
            else if(name=="zero")value="0";
            else if(name=="one"){value="1";expected=1.f;}
            else if(name=="half"){value="0.5";expected=.5f;}
            else if(name=="nan")value="nan";
            else if(name=="inf")value="inf";
            else if(name=="negative-inf")value="-inf";
            else if(name=="invalid")value="not-a-number";
            else if(name=="overflow")value="1e999";
            else if(name=="roundtrip"){value="0.375";expected=.375f;}
            else throw std::runtime_error("unknown config case");
            config.Load("[DlssNr]\n"+(value.empty()?std::string{}:"NrChromaFidelity="+value+"\n"));
        }
        const float observed=config.NrChromaFidelity.value_or_default();
        require(std::isfinite(observed),"Config retained a non-finite chroma value");
        require(std::abs(observed-expected)<=1e-6f,"Config default/finite clamp differs");
        saved=config.Save();CSimpleIniA reread;reread.LoadData(saved.c_str());
        const char* text=reread.GetValue("DlssNr","NrChromaFidelity",nullptr);
        require(text!=nullptr,"Config save omitted NrChromaFidelity");
        require(std::string(text)==(expected==0.f?"auto":std::to_string(expected)),"Config save differs from the chosen/default value");
        config.NrChromaFidelity.reset();config.Load(saved);
        require(std::isfinite(config.NrChromaFidelity.value_or_default()) &&
                std::abs(config.NrChromaFidelity.value_or_default()-expected)<=1e-6f,"Config read/write roundtrip differs");
        std::cout<<"{\"passed\":true,\"effective\":"<<observed<<",\"saved_value\":"<<std::quoted(text)<<"}\n";
        return 0;
    }catch(const std::exception& error){
        std::cout<<"{\"passed\":false,\"error\":"<<std::quoted(error.what())<<"}\n";return 1;
    }
}
'''


DX12_FIXTURE = r'''
#include <bit>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>
using UINT=std::uint32_t;
// @@CONSTANTS@@
// @@PRODUCTION_SIZE_ASSERT@@
struct RootConstants{UINT ShaderRegister=99,RegisterSpace=99,Num32BitValues=99;};
struct RootParameter{RootConstants Constants;};
static RootConstants Root(){
    RootParameter params[3]{};
    // @@ROOT_ASSIGNMENT@@
    return params[1].Constants;
}
struct Capture{
    UINT root=0,count=0,offset=0,calls=0;
    std::vector<std::uint32_t> words;
    void SetComputeRoot32BitConstants(UINT index,UINT values,const void* source,UINT first){
        if(values*4>sizeof(Constants))throw std::runtime_error("constant upload reads past the actual Constants struct");
        root=index;count=values;offset=first;++calls;words.resize(values);
        std::memcpy(words.data(),source,values*4);
    }
};
static Capture Invoke(// @@ARGUMENT@@
){
    // Exact entry prefix of the real Record method, before resource validation.
    // @@RECORD_PREFIX@@
    const UINT width=1920,height=1080,tilesX=60,capture=7;
    struct {UINT epoch=3;} mode;
    struct {bool initialized=true;} s;
    const bool manualLock=false;
    const float strength=1.f,dt=.016f;
    // @@CONSTANT_INITIALIZER@@
    Capture recorded;auto* cmd=&recorded;
    // @@UPLOAD@@
    return recorded;
}
static void require(bool ok,const char* text){if(!ok)throw std::runtime_error(text);}
int main(int argc,char** argv){
    const std::string name=argc>1?argv[1]:"";
    const auto root=Root();Capture recorded;float observed=0.f,expected=0.f;
    try{
        if(name=="layout")require(sizeof(Constants)==36,"actual Constants is not 36 bytes");
        else if(name=="root")require(root.ShaderRegister==0&&root.RegisterSpace==0&&root.Num32BitValues==9,"actual root signature does not declare nine 32-bit constants");
        else{
            if(name=="upload"||name=="default")recorded=Invoke();
            else{
#if HAS_RECORD_FIDELITY
                float input=0.f;
                if(name=="zero"){}
                else if(name=="one"){input=1.f;expected=1.f;}
                else if(name=="half"){input=.5f;expected=.5f;}
                else if(name=="quarter"){input=.375f;expected=.375f;}
                else if(name=="low")input=-.25f;
                else if(name=="high")input=1.25f;
                else if(name=="nan")input=std::numeric_limits<float>::quiet_NaN();
                else if(name=="inf")input=std::numeric_limits<float>::infinity();
                else if(name=="negative-inf")input=-std::numeric_limits<float>::infinity();
                else throw std::runtime_error("unknown DX12 case");
                recorded=Invoke(input);
#else
                throw std::runtime_error("Record has no chromaFidelity argument in this source");
#endif
            }
            require(recorded.calls==1&&recorded.root==1&&recorded.count==9&&recorded.offset==0,"actual root upload did not supply nine constants at slot one");
            require(recorded.words.at(0)==1920&&recorded.words.at(1)==1080&&recorded.words.at(2)==60&&
                    recorded.words.at(3)==7&&recorded.words.at(4)==3&&recorded.words.at(5)==0&&
                    std::bit_cast<float>(recorded.words.at(6))==1.f&&
                    std::bit_cast<float>(recorded.words.at(7))==.016f,"existing eight root constant values changed");
            observed=std::bit_cast<float>(recorded.words.at(8));
            require(std::isfinite(observed)&&observed==expected,"Record did not neutralize invalid chroma input or upload the valid value");
        }
        std::cout<<"{\"passed\":true,\"size\":"<<sizeof(Constants)<<",\"root_count\":"<<root.Num32BitValues
            <<",\"upload_count\":"<<recorded.count<<",\"chroma\":"<<observed<<"}\n";return 0;
    }catch(const std::exception& error){
        std::cout<<"{\"passed\":false,\"size\":"<<sizeof(Constants)<<",\"root_count\":"<<root.Num32BitValues
            <<",\"upload_count\":"<<recorded.count<<",\"error\":"<<std::quoted(error.what())<<"}\n";return 1;
    }
}
'''


def extract(header, config, dx12):
    declaration = re.search(r"CustomOptional<float>\s+NrChromaFidelity\s*\{[^;]+;", header)
    read = re.search(r'if\s*\(\s*auto\s+value\s*=\s*readFloat\(\s*"DlssNr"\s*,\s*"NrChromaFidelity"\s*\);\s*value\.has_value\(\)\s*\)\s*NrChromaFidelity\.set_from_config\([^;]+;', config)
    save = re.search(r'ini\.SetValue\("DlssNr",\s*"NrChromaFidelity",[^;]+;', config)
    record = block(dx12, "    ID3D12Resource* Record(")
    opening = record.index("{")
    signature = record[:opening]
    argument = re.search(r"float\s+chromaFidelity\s*(?:=\s*[^,)]+)?", signature)
    prefix = record[opening + 1:record.index("        if(mode.SelectManual(")]
    constants = block(dx12, "    struct Constants") + ";"
    size_assert = re.search(r"static_assert\(sizeof\(Constants\)\s*==\s*\d+\);", dx12)
    root = re.search(r"params\[1\]\.Constants\s*=\s*\{[^;]+;", dx12)
    initializer = re.search(r"const Constants constants\s*\{[^;]+;", record)
    upload = re.search(r"cmd->SetComputeRoot32BitConstants\([^;]+;", record)
    schemas = {
        "config_declaration": bool(declaration), "config_read_statement": bool(read),
        "config_save_statement": bool(save), "record_fidelity_argument": bool(argument),
        "record_fidelity_default": bool(argument and "=" in argument.group()),
        "record_fidelity_entry_validation": "chromaFidelity" in prefix,
    }
    config_parts = {
        "OPTIONAL": block(header, "enum HasDefaultValue") + ";\n" +
                    block(header, "template <class T, HasDefaultValue defaultState = WithDefault> class CustomOptional") + ";",
        "IS_FLOAT": block(config, "static inline bool isFloat("),
        "GET_FLOAT": block(config, "std::string GetFloatValue("),
        "DECLARATION": declaration.group() if declaration else "",
        "READ": read.group() if read else "", "SAVE": save.group() if save else "",
        "READ_FLOAT": block(config, "std::optional<float> Config::readFloat("),
    }
    dx12_parts = {"CONSTANTS": constants, "PRODUCTION_SIZE_ASSERT": size_assert.group(),
                  "ROOT_ASSIGNMENT": root.group(), "ARGUMENT": argument.group() if argument else "",
                  "RECORD_PREFIX": prefix, "CONSTANT_INITIALIZER": initializer.group(), "UPLOAD": upload.group()}
    return schemas, config_parts, dx12_parts


def compile_fixture(root, out, name, template, parts, compiler, has_argument=False):
    unit = template
    for key, value in parts.items():
        unit = unit.replace("// @@" + key + "@@", value)
    if "@@" in unit:
        raise RuntimeError("Unexpanded test fixture marker")
    unit = f"#define HAS_RECORD_FIDELITY {int(has_argument)}\n" + unit
    source, executable = out / (name + ".cpp"), out / name
    source.write_text(unit)
    command = [compiler, "-std=c++20", "-O1", "-g", "-fsanitize=undefined", "-fno-sanitize-recover=all",
               "-I" + str(root / "external/simpleini"), str(source), "-o", str(executable)]
    result = subprocess.run(command, text=True, capture_output=True)
    log = out / (name + "-compile.log");log.write_text(result.stdout + result.stderr)
    return executable, {"command": command, "exit_code": result.returncode, "log": str(log)}


def execute(executable, case):
    result = subprocess.run([str(executable), case], text=True, capture_output=True, timeout=10)
    try:
        observed = json.loads(result.stdout)
    except json.JSONDecodeError:
        observed = None
    return {"case": case, "passed": result.returncode == 0, "exit_code": result.returncode,
            "observed": observed, "stderr": result.stderr, "stdout": result.stdout if observed is None else ""}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--compiler", default="c++")
    args = parser.parse_args();root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    raw = {path: (root / path).read_bytes() for path in PATHS}
    schema, config_parts, dx12_parts = extract(*(raw[path].decode() for path in PATHS))
    builds, cases = {}, []
    for name, template, parts, names, available in (
        ("config", CONFIG_FIXTURE, config_parts, CONFIG_CASES,
         all(schema[key] for key in ("config_declaration", "config_read_statement", "config_save_statement"))),
        ("dx12", DX12_FIXTURE, dx12_parts, DX12_CASES, True),
    ):
        (out / (name + "-production-sections.json")).write_text(json.dumps(parts, ensure_ascii=False, indent=2) + "\n")
        if not available:
            builds[name] = {"attempted": False, "status": "schema_RED",
                            "reason": "C4 Config declaration/read/save is absent; no substitute implementation was generated."}
            print(name, "schema RED: production feature is absent")
            continue
        executable, build = compile_fixture(root, out, name, template, parts, args.compiler,
                                            schema["record_fidelity_argument"])
        builds[name] = dict(attempted=True, **build)
        if build["exit_code"]:
            print(Path(build["log"]).read_text(), file=sys.stderr)
            continue
        for case in names:
            row = execute(executable, case);row["group"] = name;cases.append(row)
            print(name, case, "PASS" if row["passed"] else "FAIL", (row["observed"] or {}).get("error", ""))
    unchanged = all((root / path).read_bytes() == data for path, data in raw.items())
    passed = (all(schema.values()) and unchanged and len(cases) == len(CONFIG_CASES) + len(DX12_CASES)
              and all(row["passed"] for row in cases))
    report = {"passed": passed, "schema": schema, "schema_status": "GREEN" if all(schema.values()) else "RED",
              "builds": builds, "cases": cases, "cases_passed": sum(r["passed"] for r in cases),
              "cases_failed": sum(not r["passed"] for r in cases),
              "cases_not_executed": len(CONFIG_CASES) + len(DX12_CASES) - len(cases),
              "source_sha256": {p: hashlib.sha256(v).hexdigest() for p, v in raw.items()},
              "source_unchanged": unchanged,
              "windows_executed": False, "d3d_executed": False, "hardware_gpu_executed": False,
              "game_executed": False, "scope": __doc__}
    (out / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
