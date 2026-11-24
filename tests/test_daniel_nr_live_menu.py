#!/usr/bin/env python3
"""Real ImGui edits must reach the running Daniel session's private INI.

The break caught here is a missing delivery side effect after a menu edit: the
Config request changes, but the file supplied to the already-started host keeps
its startup value. Expectations are literal, never made with GameSettings.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
from test_daniel_bootstrap import carrier_route, cpp_block

CASES = ("quality", "passes", "structure", "tone", "drag_release",
         "unchanged_redraw", "failed_write_retry", "failed_revert",
         "hide_mid_drag", "hide_failed_retry", "model", "fast_hide_retry", "fast_fraction", "fast_enable_failure", "fast_request_aba",
         "temp_collision", "temp_collision_budget", "temp_cleanup_retry", "fast_ini_strength",
         "fg_stage_on", "fg_restart_on", "fg_stage_off", "fg_restart_off", "fg_missing")


def compose(repo, out):
    runtime = repo / "OptiScaler/framegen/nvngx/DanielRuntime.cpp"
    menu = repo / "OptiScaler/dlssnr/DlssNr_Menu.cpp"
    common_menu = repo / "OptiScaler/menu/menu_common.cpp"
    config = repo / "OptiScaler/Config.h"
    fake = repo / "tests/daniel_runtime_win32_fake.h"
    template = repo / "tests/daniel_nr_live_menu.cpp.in"
    config_text = config.read_text()
    # Use the production assignment/default semantics for the edited fields.
    option_type = "\n".join((
        cpp_block(config_text, "enum HasDefaultValue") + ";",
        cpp_block(config_text, "template <class T, HasDefaultValue defaultState = WithDefault> class CustomOptional") + ";",
    ))
    fields = re.findall(
        r"^    CustomOptional<[^\n]+> (?:DanielNrPasses|DanielNrQuality|DanielNrStructure|DanielNrTone|DanielNrModel|DanielNrFastEnabled|DanielNrFastStrength|NrBackend)\s*\{[^\n]+$",
        config_text, re.M,
    )
    if len(fields) != 8:
        raise RuntimeError("production Daniel Config field seam changed")
    boundary = fake.read_text().replace("// @CARRIER_ROUTE@", carrier_route(repo))
    boundary, removed = re.subn(r"^    CfgOpt<[^\n]+DanielNr[^\n]*\n", "", boundary, flags=re.M)
    if removed != 6:
        raise RuntimeError("Win32 fixture Daniel field seam changed")
    boundary = boundary.replace("struct Config {", "struct Config {\n" + "\n".join(fields), 1)
    # The vendor host is the external boundary. File-writing behavior stays in
    # the real runtime; no fixture computes or writes the expected private INI.
    host = cpp_block(boundary, "static int HostStart(")
    boundary = boundary.replace(host, """static int HostStart(const DanielRuntime::Contract::HostArgs* args) {
    ++hostCalls; argsRetained = args; return 1;
}""", 1)
    # Observe the real writer's external CreateFileW boundary without replacing
    # any writing/flush/rename/readback behavior. An unchanged mtime alone could
    # conceal a failed write attempted on every redraw.
    create_file = cpp_block(boundary, "template<class C> static HANDLE CreateFileW(")
    counted_create = create_file.replace("{", """{
    if (creation == CREATE_NEW && access == GENERIC_WRITE)
        fixturePrivateWriteAttempts.fetch_add(1, std::memory_order_relaxed);""", 1)
    boundary = boundary.replace(create_file,
        "static std::atomic<unsigned> fixturePrivateWriteAttempts {0};\n" + counted_create, 1)
    menu_text = menu.read_text()
    controls = cpp_block(menu_text,
                         "if (Backend::ActiveKindFromConfig() == Backend::Kind::Daniel ||")
    # Keep the actual hidden-menu branch in the executed path. On the original
    # source it is just `if (!_isVisible) return;`: no fixture publisher fills
    # that missing side effect, so the regression fails at the INI assertion.
    main_window = cpp_block(common_menu.read_text(), "void MenuCommon::RenderMainMenuWindow(")
    guard_match = re.search(r"if\s*\(\s*!_isVisible\s*\)\s*", main_window)
    if not guard_match:
        raise RuntimeError("production hidden-menu guard seam changed")
    if main_window[guard_match.end()] == "{":
        hidden_guard = cpp_block(main_window, guard_match.group())
    else:
        guard_return = re.match(r"return\s*;", main_window[guard_match.end():])
        if not guard_return:
            raise RuntimeError("production hidden-menu guard is neither a block nor a return")
        hidden_guard = main_window[guard_match.start():guard_match.end() + guard_return.end()]
    # When the production fix adds shared state and its no-ImGui commit helper,
    # compile those exact definitions. Their absence remains a behavioral RED,
    # not a compile failure and not a test-owned implementation of the writer.
    hide_support = ""
    if "void CommitPendingDanielNrSettings(" in menu_text:
        shared_state = re.findall(
            r"^static std::optional<DanielRuntime::Shared::NrSettings>\s+"
            r"(?:danielFailedSettings|danielUnfinishedSettings)\s*(?:\{\})?;[ \t]*$",
            menu_text, re.M,
        )
        if len(shared_state) != 2:
            raise RuntimeError("production pending Daniel settings state seam changed")
        hide_support = "\n".join(shared_state + [
            cpp_block(menu_text, "void CommitPendingDanielNrSettings(")])
    body = re.sub(r"^\s*#include.*$", "", runtime.read_text(), flags=re.M)
    # Real [DlssNr] SaveIni/Reload statements and SimpleIni on disk. Only the
    # unrelated config logger is omitted on the native Linux fixture boundary.
    config_cpp = config.with_suffix(".cpp")
    config_impl = config_cpp.read_text()
    reads = [line.strip() for line in config_impl.splitlines()
             if any(f"{key}.set_from_config" in line for key in
                    ("DanielNrModel", "DanielNrFastEnabled", "DanielNrFastStrength"))]
    writes = [line.strip() for line in config_impl.splitlines()
              if any(f'ini.SetValue("DlssNr", "{key}"' in line for key in
                     ("DanielNrModel", "DanielNrFastEnabled", "DanielNrFastStrength"))]
    readers = [cpp_block(config_impl, "std::optional<" + ret + "> Config::read" + name + "(")
               .replace("Config::", "") for ret, name in (("std::string","String"),("float","Float"),("bool","Bool"))]
    readers[0] = re.sub(r"^.*_log.push_back.*$", "", readers[0], flags=re.M).replace("bool lowercase)", "bool lowercase = false)")
    config_io = "\n".join(['#include <SimpleIni.h>', '#include <algorithm>',
        cpp_block(config_impl,"std::string GetBoolValue("), cpp_block(config_impl,"std::string GetFloatValue("),
        cpp_block(config_impl,"static inline bool isFloat("),
        cpp_block(config_impl,"static std::optional<float> ReadDanielFastStrength("),
        'struct SavedPrefs : Config { CSimpleIniA ini;', *readers,
        'void Save(const char* path) {', *writes, 'assert(ini.SaveFile(path) == SI_OK); }',
        'void Load(const char* path) { assert(ini.LoadFile(path) == SI_OK);', *reads, '} };'])
    fg_menu_header=(repo/"OptiScaler/menu/menu_common.h").read_text()
    ui=common_menu.read_text()
    fg_option=cpp_block(fg_menu_header,"template <typename T> struct MenuOption")+";"
    fg_combo=cpp_block(ui,"template <typename TStorage, typename T>\nvoid MenuCommon::PopulateCombo").replace("MenuCommon::","")
    fg_availability=next(line for line in ui.splitlines() if "const bool danielFilesAvailable =" in line)
    start=ui.index("    nvngxOptions.push_back({ FGNvngxReplacement::Daniel")
    fg_option_setup=ui[start:ui.index("    // Third party",start)]
    fg_edit=cpp_block(ui,"auto nvngxCombo =")+";"
    start=config_impl.index('        std::string FGNvngxReplacementString =')
    fg_save=config_impl[start:config_impl.index('        const auto danielPath',start)]
    start=config_impl.index('            if (auto FGNvngxReplacementString =')
    fg_load=cpp_block(config_impl[start:],"if (auto FGNvngxReplacementString =")
    fg_ui=(repo/"tests/daniel_fg_selection_menu238.inc").read_text().replace("// @OPTION@",fg_option).replace(
        "// @COMBO@",fg_combo).replace("// @AVAILABLE@",fg_availability).replace("// @PROVIDER@",fg_option_setup).replace(
        "// @EDIT@",fg_edit).replace("// @SAVE@",fg_save).replace("// @LOAD@",fg_load)
    generated = (template.read_text().replace("// @FG_UI@",fg_ui).replace("// @OPTION_TYPE@", option_type)
                 .replace("// @CONFIG_IO@", config_io).replace("// @BOUNDARY@", boundary).replace("// @RUNTIME@", body)
                 .replace("// @MENU_CONTROLS@", controls)
                 .replace("// @MENU_HIDE_SUPPORT@", hide_support)
                 .replace("// @MENU_HIDE_GUARD@", hidden_guard))
    source = out / "daniel_nr_live_menu.cpp"
    source.write_text(generated)
    return source, [runtime, menu, common_menu, config, config_cpp, repo / "external/simpleini/SimpleIni.h", fake, template, Path(__file__),
                    repo / "tests/test_daniel_bootstrap.py",
                    repo / "OptiScaler/framegen/nvngx/DanielSharedSettings.h",
                    repo / "OptiScaler/framegen/nvngx/DanielRuntimePaths.h",
                    repo / "OptiScaler/framegen/nvngx/DanielHostContract.h"]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if out.is_relative_to(repo):
        parser.error("--out must be outside the source checkout")
    out.mkdir(parents=True, exist_ok=True)
    source, inputs = compose(repo, out)
    imgui = repo / "OptiScaler/include/imgui"
    user_config = out / "imgui-test-config.h"
    user_config.write_text('#include "' + str(imgui / "imconfig.h") + '"\n#undef IMGUI_ENABLE_FREETYPE\n')
    imgui_sources = [imgui / (name + ".cpp")
                     for name in ("imgui", "imgui_draw", "imgui_tables", "imgui_widgets")]
    inputs.extend(imgui_sources + [repo/"tests/daniel_fg_selection_menu238.inc", repo/"OptiScaler/menu/menu_common.h"])
    before = {str(p.relative_to(repo)): digest(p) for p in inputs}
    command = ["c++", "-std=c++20", "-O0", "-g", "-pthread",
               "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
               "-DIMGUI_ENABLE_TEST_ENGINE", '-DIMGUI_USER_CONFIG="' + str(user_config) + '"',
               "-I" + str(repo / "external/simpleini"), "-I" + str(repo / "OptiScaler"), "-I" + str(repo / "OptiScaler/include"), "-I" + str(imgui),
               str(source), *map(str, imgui_sources), "-o", str(out / "menu")]
    built = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(built.stdout + built.stderr)
    cases = []
    if built.returncode:
        print(built.stdout + built.stderr)
    else:
        for name in CASES:
            run = subprocess.run([str(out / "menu"), name, str(out / ("fixture-" + name))],
                                 capture_output=True, text=True, timeout=20,
                                 env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0",
                                      "PYTHONDONTWRITEBYTECODE": "1"})
            log = out / (name + ".log")
            log.write_text(run.stdout + run.stderr)
            cases.append(dict(name=name, exit_code=run.returncode, log=log.name, log_sha256=digest(log)))
            print(name, run.returncode, (run.stdout + run.stderr).strip(), flush=True)
    unchanged = before == {str(p.relative_to(repo)): digest(p) for p in inputs}
    report = dict(passed=built.returncode == 0 and len(cases) == len(CASES)
                  and all(row["exit_code"] == 0 for row in cases) and unchanged,
                  compile_exit_code=built.returncode, compile_command=command, cases=cases,
                  sources=before, source_unchanged=unchanged, actual_imgui=True,
                  actual_runtime=True, actual_config_option_type=True, actual_filesystem=True,
                  actual_menu_visibility_guard=True,
                  windows_executed=False, gpu_executed=False, real_host_executed=False,
                  scope="Actual ImGui controls and complete DanielRuntime.cpp; private INI delivery, not host reload or rendered pixels.")
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
