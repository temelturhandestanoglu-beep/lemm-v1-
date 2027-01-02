"""AYAR-01. Exercise both methods through Config, SimpleIni and the real ABI mapping."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path.cwd()
sys.path.insert(0, str(root / "tests/lemmylevni2"))
from profile218 import backend, opti, src

probe = r"""
#include <clocale>
#include <locale>

constexpr auto shared = "MochizukiRenoFastStrength";
constexpr auto sade = "MochizukiRenoSadeStrength";
constexpr auto extrap = "MochizukiRenoExtrapolationStrength";
const char* get(const char* key) { return ini.GetValue("DlssNr", key, "<absent>"); }

void check(bool ok, const char* test) {
    if (!ok) {
        std::cerr << "FAIL " << test << " shared=" << get(shared) << " sade=" << get(sade)
                  << " extrap=" << get(extrap) << " locale=" << std::locale().name() << "\n";
        std::exit(1);
    }
}

void openProfile(const std::string& data = "[DlssNr]\nMochizukiRenoPassesMode=1\n") {
    ini.Reset();
    check(ini.LoadData(data) >= 0, "load");
}
void verify(Config& config, bool isExtrap, float expected) {
    check(PassMode217(&config) == (isExtrap ? 2 : 1), "method");
    MochizukiNrControls abi{};
    Fill(config, abi);
    check(abi.reno_fast_sade == (isExtrap ? 0u : 3u), "Sade ABI");
    check(abi.reno_fast_strength == expected, "strength ABI");
    if (isExtrap) check(abi.reno_fast_passes_0 == expected && !abi.reno_fast_method, "Extrapolation ABI");
}
void select(Config& cfg, bool isExtrap) {
    cfg.MochizukiRenoFastUseExtrapolation = isExtrap;
    cfg.RestorePassStrength();
}
std::string loadLocale(const char* name) {
    const std::locale requested(name);
    std::locale::global(requested);
    return requested.name(); // The POSIX alias canonicalizes to C.
}
void unmodified(const std::string& before) {
    check(before == std::setlocale(LC_NUMERIC, nullptr), "C locale changed");
}
int main(int argc, char** argv) {
    if (argc < 3) return 2;
    std::map<std::string, std::vector<std::string>> writes;
    for (int i = 1; i < argc; ++i) {
        const auto selected = loadLocale(argv[i]);
        const std::string before = std::setlocale(LC_NUMERIC, nullptr);
        for (bool last : {false,true}) {
            openProfile();
            Config cfg;
            cfg.Load();
            select(cfg, !last);
            cfg.EditPassStrength(last ? 1.25f : 2.6f);
            select(cfg, last);
            cfg.EditPassStrength(last ? 2.6f : 1.25f);
            verify(cfg, last, last ? 2.6f : 1.25f);
            cfg.Save();
            for (const char* key : {shared,sade,extrap})
                check(std::string(get(key)).find('.') != std::string::npos, "portable decimal");
            std::string saved;
            check(ini.Save(saved) >= 0, "save");
            writes[argv[i]].push_back(saved);
            unmodified(before);
            check(std::locale().name() == selected, "C++ writer locale changed");
        }
    }

    unsigned restarts = 0, edits = 0, invalid = 0, valid = 0, partial = 0;
    for (const auto& reader : writes) {
        const auto selected = loadLocale(reader.first.c_str());
        const std::string before = std::setlocale(LC_NUMERIC, nullptr);
        for (const auto& writer : writes) {
            for (bool last : {false,true}) {
                openProfile(writer.second.at(last));
                Config cfg;
                cfg.Load();
                verify(cfg, last, last ? 2.6f : 1.25f);
                select(cfg, !last);
                verify(cfg, !last, last ? 1.25f : 2.6f);
                ++restarts;
            }
        }
        // A single comma is decimal in this 1..3 range. A thousands group cannot be a valid strength.
        for (auto [text, expected] : std::map<std::string, float>{
            {"1.250000",1.25f}, {"1,250000",1.25f}, {"2,60",2.6f}, {"2.60",2.6f}, {"2.00",2.f},
            {"1,234",1.234f}, {"1.234",1.234f}, {"+1.5",1.5f}, {"15e-1",1.5f}, {"1",1.f}, {"3",3.f},
            {"0.99",1.f}, {"-2",1.f}, {"3.01",3.f}}) {
            openProfile();
            ini.SetValue("DlssNr", shared, text.c_str());
            Config cfg;
            cfg.Load();
            verify(cfg, false, expected);
            cfg.Save();
            check(text == get(shared), "legacy lexeme changed");
            check(!cfg.MochizukiRenoSadeStrength && !cfg.MochizukiRenoExtrapolationStrength, "legacy split");
            ++valid;
        }
        for (const char* bad : {"", "auto", "nAn", "+nan(2)", "-Infinity", "inf", "0x2", "1.25xyz",
                                "1.2.3", "1,23,4", "1,234.5", "1.234,5", "2 500", "1e99", "2e-99", "+-2"}) {
            for (const char* key : {shared,sade,extrap}) {
                openProfile();
                ini.SetValue("DlssNr", key, bad);
                Config cfg;
                cfg.Load();
                verify(cfg, false, 2.f);
                check(!cfg.MochizukiRenoFastStrength && !cfg.MochizukiRenoSadeStrength &&
                      !cfg.MochizukiRenoExtrapolationStrength, "invalid key accepted");
                cfg.Save();
                check(std::string(bad) == get(key), "invalid text rewritten on unrelated save");
                ++invalid;
            }
        }
        for (auto key : {sade, extrap}) for (bool useExtrap : {false, true}) for (bool fallback : {false, true}) {
            openProfile();
            if (fallback) ini.SetValue("DlssNr", shared, "1,500000");
            ini.SetValue("DlssNr", key, "2,60");
            ini.SetValue("DlssNr", "MochizukiRenoFastUseExtrapolation", useExtrap ? "true" : "false");
            Config cfg;
            cfg.Load();
            verify(cfg, useExtrap, useExtrap == (key == extrap) ? 2.6f : fallback ? 1.5f : 2.f);
            cfg.Save();
            check(std::string(get(shared)) == (fallback ? "1,500000" : "<absent>") &&
                  std::string(get(key)) == "2,60" &&
                  std::string(get(key == sade ? extrap : sade)) == "<absent>", "partial profile modified");
            select(cfg, key == sade);
            cfg.EditPassStrength(1.75f);
            cfg.Save();
            check(std::string(get(key)) == "2,60", "one-sided key lost");
            Config changed;
            changed.Load();
            verify(changed, key == sade, 1.75f);
            select(changed, key == extrap);
            verify(changed, key == extrap, 2.6f);
            ++partial;
        }
        for (float x : {1.f,1.25f,1.2345678f,2.f,2.6f,2.9999998f,3.f}) {
            openProfile();
            ini.SetValue("DlssNr", shared, "1,250000");
            ini.SetValue("DlssNr", sade, "1,25");
            ini.SetValue("DlssNr", extrap, "2.600000");
            Config cfg;
            cfg.Load();
            verify(cfg, false, 1.25f);
            cfg.Save();
            check(std::string(get(shared))=="1,250000" && std::string(get(sade))=="1,25" &&
                  std::string(get(extrap))=="2.600000", "unrelated save changed text");
            cfg.EditPassStrength(x);
            cfg.Save();
            check(std::string(get(extrap)) == "2.600000", "inactive preference changed");
            Config reopened;
            reopened.Load();
            verify(reopened, false, x);
            select(reopened, true);
            verify(reopened, true, 2.6f);
            ++edits;
        }
        unmodified(before);
        check(std::locale().name() == selected, "C++ reader locale changed");
        std::cout << "reader=" << reader.first << " writers=" << writes.size() << " both methods PASS\n";
    }
    check(writes.size() == unsigned(argc - 1), "duplicate or missing locale");
    std::cout << "PASS locales=" << writes.size() << " restarts=" << restarts << " legacy=" << valid
              << " invalid=" << invalid << " partial=" << partial << " edits=" << edits << "\n";
}
"""

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--all", action="store_true", help="cross all installed Linux locales")
args = parser.parse_args()
if os.name == "nt":
    if args.all:
        parser.error("--all requires locale -a")
    locales = ["C", "tr-TR", "en-US", "de-DE", "fr-FR"]
else:
    locales = ["C", "tr_TR.utf8", "en_US.utf8", "de_DE.utf8", "fr_FR.utf8"]
    if args.all:
        available = subprocess.check_output(["locale", "-a"], text=True).splitlines()
        if not set(locales) <= set(available):
            sys.exit("Required locales missing")
        locales = sorted(available)
with tempfile.TemporaryDirectory() as temp:
    work = Path(temp)
    source = work / "profile.cpp"
    source.write_text("#define NOMINMAX\n#include <ranges>\n#include <locale>\n" + src + probe, encoding="utf8")
    binary = work / ("profile.exe" if os.name == "nt" else "profile")
    if os.name == "nt":
        cmd = ["cl", "/nologo", "/std:c++latest", "/MD", "/EHsc", "/O2", "/fp:fast", "/utf-8",
               *["/I"+str(p) for p in (root/"external/simpleini", opti, backend)], source, "/Fe:"+str(binary)]
    else:
        cmd = ["g++", "-std=c++20", "-O2", "-ffast-math", "-Wall", "-Wextra", "-Werror", "-no-pie",
               "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-isystem", root/"external/simpleini",
               "-I", opti, "-I", backend, source, "-o", binary]
    subprocess.run(cmd, cwd=work, check=True)
    for f in (Path(__file__), opti/"Config.cpp", opti/"PassStrengthIni.h", source, binary):
        if f.is_file():
            print(f.name, hashlib.sha256(f.read_bytes()).hexdigest(), flush=True)
    sys.exit(subprocess.run([binary, *locales], cwd=work).returncode)
