#!/usr/bin/env python3
"""E1 menu placement and unchanged 1.1.4 threshold/configuration contract."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

BASE = 'e5013a88ee12281b31d363ab5cf0125ae170d9ec'
MENU = 'OptiScaler/dlssnr/DlssNr_Menu.cpp'


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def block(text, marker):
    start = text.index(marker)
    opening = text.index('{', start)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def threshold_reads(data):
    return re.findall(rb'^[ \t]*F5Confidence(?:Enter|Exit)Percent\.set_from_config\(readUInt\([^\n]*\n[ \t]*\.transform[^\n]*\n', data, re.M)


def threshold_saves(data):
    return [line for line in data.splitlines(keepends=True)
            if b'ini.SetValue(' in line and b'F5Confidence' in line]


def run(repo):
    menu = (repo / MENU).read_text()
    config_h = (repo / 'OptiScaler/Config.h').read_bytes()
    config_cpp = (repo / 'OptiScaler/Config.cpp').read_bytes()
    baseline_h = git(repo, 'show', BASE + ':OptiScaler/Config.h')
    baseline_cpp = git(repo, 'show', BASE + ':OptiScaler/Config.cpp')
    cases = []

    def check(name, fn):
        try:
            details = fn()
            cases.append(dict(case=name, passed=True, details=details))
        except (AssertionError, ValueError) as error:
            cases.append(dict(case=name, passed=False, error=str(error)))

    def sliders():
        engine = block(menu, 'if (engine == 1) {')
        for token in ('##F5Enter115', '##F5Exit115'):
            assert menu.count(token) == 1, 'Required unique slider is missing: ' + token
            assert re.search(r'ImGui::SliderInt\("[^"\n]*' + token, engine), 'Slider is outside engine == 1: ' + token
        assert engine.index('incorrect depth convention can worsen results.') < engine.index('##F5Enter115') < engine.index('##F5Exit115')
        assert 'ImGuiSliderFlags_AlwaysClamp' in engine
        return dict(sliders=2, inside_engine_1=True)

    def defaults():
        for name, value in (('Enter', 15), ('Exit', 10)):
            expression = rb'^.*CustomOptional<uint32_t> F5Confidence' + name.encode() + rb'Percent \{ ' + str(value).encode() + rb' \};[^\n]*\n'
            actual = re.findall(expression, config_h, re.M)
            expected = re.findall(expression, baseline_h, re.M)
            assert len(actual) == len(expected) == 1 and actual == expected, 'Threshold default differs: ' + name
        return dict(enter=15, exit=10, byte_equal=True)

    def reads():
        actual, expected = threshold_reads(config_cpp), threshold_reads(baseline_cpp)
        assert len(actual) == len(expected) == 2 and actual == expected, '1.1.4 threshold INI read statements changed'
        return dict(statements=2, byte_equal=True)

    def saves():
        actual, expected = threshold_saves(config_cpp), threshold_saves(baseline_cpp)
        assert len(actual) == len(expected) == 2 and actual == expected, '1.1.4 threshold INI write lines changed'
        return dict(statements=2, byte_equal=True)

    def scope():
        # Later items may edit Config; inspect the actual E1 commit once it exists.
        commits = git(repo, 'log', '--format=%H', '--grep=^E1:', BASE + '..HEAD').decode().splitlines()
        if commits:
            assert len(commits) == 1, 'E1 commit identity is ambiguous'
            revision = commits[0]
            paths = git(repo, 'diff-tree', '--no-commit-id', '--name-only', '-r', revision, '--', 'OptiScaler', 'third_party', 'external').decode().splitlines()
        else:
            revision = 'working-tree-against-HEAD'
            paths = git(repo, 'diff', '--name-only', 'HEAD', '--', 'OptiScaler', 'third_party', 'external').decode().splitlines()
        assert paths == [MENU], 'E1 production change must be only the menu: ' + repr(paths)
        return dict(revision=revision, production_files=paths)

    check('two_sliders_inside_f5_block', sliders)
    check('threshold_defaults_15_10_byte_equal', defaults)
    check('ini_read_statements_byte_equal', reads)
    check('ini_write_lines_byte_equal', saves)
    check('e1_only_menu_production_change', scope)
    return cases


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    repo = args.repo.resolve()
    args.out.mkdir(parents=True, exist_ok=False)
    cases = run(repo)
    result = dict(item='E1', baseline_commit=BASE, source_commit=git(repo, 'rev-parse', 'HEAD').decode().strip(),
                  source_hashes={p: hashlib.sha256((repo / p).read_bytes()).hexdigest()
                                 for p in (MENU, 'OptiScaler/Config.h', 'OptiScaler/Config.cpp')},
                  passed=all(case['passed'] for case in cases), tests=len(cases),
                  failed=sum(not case['passed'] for case in cases), cases=cases,
                  windows_gpu_game_tested=False)
    (args.out / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
