#!/usr/bin/env python3
"""Run all inherited transaction cases and new Mochi payload failures serially."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('package', 'baseline', 'pwsh', 'verified-host-fixture', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--cases', nargs='+')
    parser.add_argument('--retired-models', type=Path,
                        help='Pinned old Experimental/INT4 model fixture for the existing upgrade-32 case')
    args = parser.parse_args()
    for key in ('package', 'baseline', 'pwsh', 'verified_host_fixture', 'out'):
        setattr(args, key, getattr(args, key).resolve())
    builder = load('v110_installer_build', HERE / 'build.py')
    builder.require(all(not args.out.is_relative_to(path) and not path.is_relative_to(args.out) for path in (args.package,args.baseline,ROOT)),
                    'Installer evidence must be disjoint from source/package inputs')
    before = builder.verify_package(args.package)
    builder.c.verify_baseline(args.baseline)
    inputs = load('v110_verified_host_input', ROOT / 'packaging/v238/integrated_fixtures.py')
    host = inputs.verified_host(args.verified_host_fixture)
    engine = load('v110_actual_matrix', HERE / 'test_install_matrix.py')
    # Keep the actual package scripts, all assertions and target transactions.
    # Only the synthetic custom provider host input is replaced by its original
    # signed release bytes; no game/provider DLL is executed by this harness.
    engine = inputs.matrix_fixture(engine, host)
    argv = [str(HERE / 'test_install_matrix.py'), '--package', str(args.package),
            '--base', str(args.baseline), '--pwsh', str(args.pwsh), '--out', str(args.out)]
    if args.cases: argv += ['--cases', *args.cases]
    if args.retired_models: argv += ['--retired-models', str(args.retired_models.resolve(strict=True))]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='mochi110-installed-host-fixture-', dir=args.out.parent) as temporary:
        location = Path(temporary) / inputs.HOST_RELATIVE
        location.parent.mkdir(parents=True)
        location.write_bytes(host)
        with patch.dict(os.environ, {'LOCALAPPDATA': temporary, 'POWERSHELL_TELEMETRY_OPTOUT': '1',
                                    'DOTNET_CLI_TELEMETRY_OPTOUT': '1', 'VSCMD_SKIP_SENDTELEMETRY': '1',
                                    'POWERSHELL_UPDATECHECK': 'Off'}), patch.object(sys, 'argv', argv):
            engine.main()
        inputs.verified_host(location)
    after = builder.verify_package(args.package)
    builder.require(before == after, 'Package changed during actual installer transactions')
    report = builder.read(args.out / 'results.json')
    builder.require(report['passed'] is True and report['input_immutable'] is True, 'Installer matrix failed')
    record = dict(schema=1, passed=True, package_identity=before,
                  results_sha256=builder.sha(args.out / 'results.json'),
                  verified_host_sha256=inputs.HOST_SHA256, host_executed=False,
                  cases=len(report['cases']), commands=len(report['commands']),
                  retired_model_cleanup=report.get('retired_model_cleanup'),
                  windows_executed=False, physical_gpu_executed=False, game_executed=False,
                  logs=[dict(path=row['log'], sha256=builder.sha(args.out / row['log'])) for row in report['commands']])
    (args.out / 'receipt.json').write_text(json.dumps(record, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
