"""Git çalışma ağacında ve teslim kaynak arşivinde aynı sürüm kimliğini okur."""
from pathlib import Path
import re
import subprocess


def source_revision(repo: Path) -> str:
    # A source archive has no .git directory. Do not accidentally identify an
    # unrelated parent repository in which the user extracted that archive.
    marker = repo / 'SOURCE_REVISION.txt'
    if (repo / '.git').exists():
        result = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD'],
                                capture_output=True, text=True)
        revision = result.stdout.strip() if result.returncode == 0 else ''
    else:
        revision = marker.read_text(encoding='ascii').strip() if marker.is_file() else ''
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise RuntimeError('Kaynak kimliği bulunamadı: geçerli Git ağacı veya SOURCE_REVISION.txt gerekir.')
    return revision
