"""Real-filesystem cases for the NGX discovery fixture."""

from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


HISTORY = 'lemmylevni-h024-history'
DLL = 'nvngx_dlss.dll'
STREAMLINE = 'OptiScaler/streamline'
TURKISH_CTYPE = 'tr_TR.utf8'


@dataclass
class Case:
    name: str
    files: dict[str, str]
    forbidden: tuple[str, ...] = ()
    directories: tuple[str, ...] = ()
    start: str = '.'
    filename: str = DLL
    include_streamline: bool = True
    output: str = 'XeFG'
    expected_path: str | None = None
    expected_content: str = ''
    opens_starting_with: tuple[str, ...] = ('.',)
    opens_required: tuple[str, ...] = ()
    opens_once: tuple[str, ...] = ()
    no_opens: bool = False


def run_case(binary, case, *, ctype=None, env=None):
    # Nest the root so walking two parents from a direct case cannot pick up a
    # marker above the temporary fixture.
    with tempfile.TemporaryDirectory(prefix='ngx-history-') as temporary:
        root = Path(temporary) / 'outer/fixture'
        (root / case.start).mkdir(parents=True)
        for directory in case.directories:
            (root / directory).mkdir(parents=True, exist_ok=True)
        for relative, content in case.files.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        command = [str(binary), str(root), 'history-search', case.start, case.filename,
                   'include' if case.include_streamline else 'default', case.output]
        if ctype is not None:
            command.append(ctype)
        run = subprocess.run(command, capture_output=True, text=True, env=env)

    selected = [line.removeprefix('selected=') for line in run.stdout.splitlines() if line.startswith('selected=')]
    contents = [line.removeprefix('content=') for line in run.stdout.splitlines() if line.startswith('content=')]
    opened = [line.removeprefix('opened=') for line in run.stdout.splitlines() if line.startswith('opened=')]
    # Fixture paths, independent of the production case-folding and component test.
    forbidden_opens = [path for path in opened if any(Path(path).is_relative_to(directory)
                                                     for directory in case.forbidden)]
    checks = {
        'probe_exited': run.returncode == 0 and not run.stderr,
        'selected_path': selected == [case.expected_path or '<none>'],
        'file_identity': contents == [case.expected_content],
        'history_never_opened': not forbidden_opens,
        'ordinary_traversal': (opened[:len(case.opens_starting_with)] == list(case.opens_starting_with)
                               and all(path in opened for path in case.opens_required)
                               and all(opened.count(path) == 1 for path in case.opens_once)
                               and (not case.no_opens or not opened)),
    }
    locale = {}
    if ctype is not None:
        active = [line.removeprefix('locale=') for line in run.stdout.splitlines() if line.startswith('locale=')]
        folded_i = [line.removeprefix('lowercase_I=') for line in run.stdout.splitlines() if line.startswith('lowercase_I=')]
        expected_i = str(ord('ı' if ctype == TURKISH_CTYPE else 'i'))
        checks['ctype_active'] = active == [ctype] and folded_i == [expected_i]
        locale = dict(ctype_requested=ctype, ctype_active=active, lowercase_I=folded_i,
                      lowercase_I_expected=expected_i)
    return dict(case=case.name, command=command, probe_exit_code=run.returncode,
                exit_code=int(not all(checks.values())), checks=checks, **locale,
                expect=dict(path=case.expected_path, content=case.expected_content,
                            forbidden=case.forbidden, opens_starting_with=case.opens_starting_with,
                            opens_required=case.opens_required, opens_once=case.opens_once, no_opens=case.no_opens),
                observed=dict(path=selected, content=contents, opened=opened, forbidden_opens=forbidden_opens),
                stdout=run.stdout, stderr=run.stderr)


def locale_cases():
    upper = HISTORY.upper()
    for name, ctype in (('c-bfs', 'C'), ('turkish-bfs', TURKISH_CTYPE)):
        yield Case(name, {f'{upper}/{DLL}': 'backup'}, (upper,), include_streamline=False), ctype
    yield Case('turkish-direct', {f'{upper}/{DLL}': 'backup'}, (upper,),
               filename=f'{upper}/{DLL}', include_streamline=False), TURKISH_CTYPE
    yield Case('turkish-history-start-root', {f'{upper}/deep/{DLL}': 'backup'}, (upper,), start=upper,
               include_streamline=False, opens_starting_with=(), no_opens=True), TURKISH_CTYPE

    project = 'outer/game/project'
    start = f'{project}/start/leaf'
    history = f'outer/game/{upper}'
    ordinary = 'outer/game/plugins/ngx'
    yield Case('turkish-fallback', {f'{history}/{DLL}': 'backup', f'{ordinary}/{DLL}': 'ordinary SDK'},
               (history,), (f'{project}/Win64MasterMasterSteamPGO',), start=start,
               include_streamline=False, expected_path=f'{ordinary}/{DLL}', expected_content='ordinary SDK',
               opens_starting_with=(start, 'outer/game'), opens_required=(ordinary,)), TURKISH_CTYPE

    forbidden_project = f'{upper}/{project}'
    yield Case('turkish-history-fallback-root', {f'{upper}/outer/game/plugins/{DLL}': 'backup'},
               (upper,), (f'{forbidden_project}/Win64MasterMasterSteamPGO',),
               start=f'{forbidden_project}/start/leaf', include_streamline=False,
               opens_starting_with=(), no_opens=True), TURKISH_CTYPE


def run_locale_cases(binary):
    env = os.environ.copy()
    env.pop('LOCPATH', None)
    listed = subprocess.run(['locale', '-a'], capture_output=True, text=True, env=env)
    setup = dict(list_exit_code=listed.returncode, installed=TURKISH_CTYPE in listed.stdout.splitlines(),
                 list_stderr=listed.stderr)
    with tempfile.TemporaryDirectory(prefix='ngx-ctype-') as temporary:
        if not setup['installed'] and (localedef := shutil.which('localedef')):
            command = [localedef, '-i', 'tr_TR', '-f', 'UTF-8', str(Path(temporary) / TURKISH_CTYPE)]
            built = subprocess.run(command, capture_output=True, text=True, env=env)
            setup['localedef'] = dict(command=command, exit_code=built.returncode,
                                      stdout=built.stdout, stderr=built.stderr)
            if built.returncode == 0:
                env['LOCPATH'] = temporary
        # The child verifies both setlocale and the Turkish lowercase-I mapping.
        return setup, [run_case(binary, case, ctype=ctype, env=env) for case, ctype in locale_cases()]


def fallback_cases():
    project = 'outer/game/project'
    start = f'{project}/start/leaf'
    for name, marker, binaries, root in (
        ('first-binaries', 'Win64', ('outer/game/Binaries',), 'outer'),
        ('second-binaries', 'WinGDK', ('outer/Binaries',), '.'),
        ('neither-binaries', 'Win64', (), 'outer'),
        ('kcd-marker', 'Win64MasterMasterSteamPGO', (), 'outer/game'),
    ):
        history = str(Path(root) / HISTORY)
        backup = {f'{history}/{DLL}': 'backup'}
        markers = (f'{project}/{marker}', *binaries)
        yield Case(f'fallback-{name}-history-only', backup, (history,), markers,
                   start=start, opens_starting_with=(start, root))
        sdk_dir = str(Path(root) / 'plugins/ngx')
        sdk_file = f'{sdk_dir}/{DLL}'
        yield Case(f'fallback-{name}-ordinary-sdk', {**backup, sdk_file: 'ordinary SDK'},
                   (history,), markers, start=start, expected_path=sdk_file,
                   expected_content='ordinary SDK', opens_starting_with=(start, root),
                   opens_required=(sdk_dir,))

    history = f'outer/{HISTORY}'
    yield Case('fallback-stops-after-first-existing-marker', {f'{history}/{DLL}': 'backup'},
               (history,), (f'{project}/Win64', f'{project}/Win64MasterMasterSteamPGO'),
               start=start, opens_starting_with=(start, 'outer'), opens_once=('outer/game',))

    start_in_history = f'{project}/{HISTORY}/leaf'
    sdk_file = f'outer/game/plugins/{DLL}'
    yield Case('history-start-still-allows-fallback-outside-history',
               {f'{start_in_history}/{DLL}': 'backup', sdk_file: 'ordinary SDK'},
               (f'{project}/{HISTORY}',), (f'{project}/Win64MasterMasterSteamPGO',),
               start=start_in_history, expected_path=sdk_file, expected_content='ordinary SDK',
               opens_required=('outer/game/plugins',), opens_starting_with=('outer/game',))

    forbidden_project = f'{HISTORY}/{project}'
    yield Case('fallback-root-inside-history',
               {f'{HISTORY}/outer/game/plugins/{DLL}': 'backup'},
               (HISTORY,), (f'{forbidden_project}/Win64MasterMasterSteamPGO',),
               start=f'{forbidden_project}/start/leaf', opens_starting_with=(), no_opens=True)


def cases():
    rollback_dll = f'{HISTORY}/transaction-1/rollback/{STREAMLINE}/{DLL}'
    streamline_dll = f'{STREAMLINE}/{DLL}'
    yield Case('only-rollback-carrier', {rollback_dll: 'rollback'}, (HISTORY,))
    yield Case('only-rollback-with-default-streamline-gate', {rollback_dll: 'rollback'}, (HISTORY,),
               include_streamline=False)
    yield Case('shallow-backup-and-legitimate-streamline',
               {f'{HISTORY}/{DLL}': 'backup', streamline_dll: 'real Streamline'},
               (HISTORY,), expected_path=streamline_dll, expected_content='real Streamline',
               opens_required=(STREAMLINE,))
    yield Case('backup-and-legitimate-streamline-in-dlssg-default',
               {f'{HISTORY}/{DLL}': 'backup', streamline_dll: 'real Streamline'},
               (HISTORY,), include_streamline=False, output='DLSSG',
               expected_path=streamline_dll, expected_content='real Streamline', opens_required=(STREAMLINE,))
    yield Case('rollback-and-legitimate-streamline',
               {rollback_dll: 'rollback', streamline_dll: 'real Streamline'},
               (HISTORY,), expected_path=streamline_dll, expected_content='real Streamline',
               opens_required=(STREAMLINE,))
    yield Case('direct-history-candidate', {f'{HISTORY}/{DLL}': 'backup'}, (HISTORY,),
               start=HISTORY, opens_starting_with=(), no_opens=True)
    yield Case('history-ancestor-of-start', {rollback_dll: 'rollback'}, (HISTORY,),
               start=f'{HISTORY}/transaction-1', opens_starting_with=(), no_opens=True)
    yield Case('multicomponent-direct-candidate', {rollback_dll: 'rollback'}, (HISTORY,),
               filename=rollback_dll)
    yield Case('lexical-history-component-before-dot-dot', {f'plugins/{DLL}': 'ordinary SDK'},
               (HISTORY,), (HISTORY,), filename=f'{HISTORY}/../plugins/{DLL}')
    yield Case('exact-history-as-matching-file', {f'plugins/{HISTORY}': 'backup'},
               filename=HISTORY, opens_required=('plugins',))
    for start in ('.', HISTORY):
        from_root = start == '.'
        yield Case('empty-history-below-root' if from_root else 'empty-history-as-root', {},
                   (HISTORY,), (f'{HISTORY}/empty/deep',), start=start,
                   opens_starting_with=('.',) if from_root else (), no_opens=not from_root)
    for depth, name in ((1, HISTORY), (3, 'LemmYlevNI-H024-HisToRy'), (12, HISTORY.upper())):
        ancestor = '/'.join(f'dir-{i}' for i in range(depth))
        history = f'{ancestor}/{name}'
        yield Case(f'history-at-depth-{depth}', {f'{history}/deep/{DLL}': 'backup'},
                   (history,), opens_required=(ancestor,))
    for directory in (f'{HISTORY}-old', f'{HISTORY}2', f'x{HISTORY}', f'.{HISTORY}',
                      f'archive-{HISTORY}', f'{HISTORY}-old/nested'):
        expected = f'{directory}/{DLL}'
        yield Case(f'similar-name-{directory.replace("/", "-")}', {expected: 'ordinary SDK'},
                   expected_path=expected, expected_content='ordinary SDK', opens_required=(directory,))
    yield Case('direct-ordinary-file-keeps-priority',
               {DLL: 'direct', f'plugins/{DLL}': 'nested', rollback_dll: 'rollback'}, (HISTORY,),
               expected_path=DLL, expected_content='direct', opens_starting_with=(), no_opens=True)
    yield Case('ordinary-bfs-keeps-shallow-priority',
               {f'plugins/deep/{DLL}': 'deep', f'vendor/{DLL}': 'shallow'},
               expected_path=f'vendor/{DLL}', expected_content='shallow', opens_required=('vendor',))
    for label, output, include in (('xefg-default', 'XeFG', False),
                                   ('xefg-include', 'XeFG', True),
                                   ('dlssg-default', 'DLSSG', False)):
        discovers = include or output == 'DLSSG'
        yield Case(f'streamline-gate-{label}', {streamline_dll: 'real Streamline'},
                   include_streamline=include, output=output, opens_required=(STREAMLINE,),
                   expected_path=streamline_dll if discovers else None,
                   expected_content='real Streamline' if discovers else '')
    yield Case('direct-streamline-keeps-priority-in-xefg', {streamline_dll: 'real Streamline'},
               start=STREAMLINE, include_streamline=False, expected_path=streamline_dll,
               expected_content='real Streamline', opens_starting_with=(), no_opens=True)
    yield from fallback_cases()
