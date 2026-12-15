"""Phase V. Offline selection for closed CI fixtures only. No directory crawl.

The caller supplies a reviewed profile independently of the input directory.
Only fixed paths within a private, static, synthetic root are accepted. The
selected bytes travel with the result. No SDK call receives an input path.
"""
from dataclasses import dataclass
import os
from pathlib import Path
import stat

from u_library import Profile, Plan, digest, resolve

EXE = 'Binaries/Win64/lab.exe'
BUILD = 'Content/Lab.build'
DB = 'ASD/default.sodb'
LIB = 'Content/ShaderArchive-Lab-PCD3D_SM6.ushaderbytecode'
CACHE = 'Content/PipelineCaches/Windows/Lab_PCD3D_SM6.stable.upipelinecache'
SIDECARS = tuple(DB+s for s in ('-wal', '-journal', '-shm'))
LIMITS = {EXE: 16 << 20, BUILD: 200, DB: 16 << 20, LIB: 16 << 20, CACHE: 74+527*128}


class Blocked(ValueError):
    pass


def need(ok, reason):
    if not ok:
        raise Blocked(reason)


@dataclass(frozen=True)
class Source:
    sha: bytes
    graphics: int
    compute: int
    compute_hashes: frozenset[bytes] = frozenset()


@dataclass(frozen=True)
class Release:
    exe: bytes
    revision: bytes
    ready: tuple[Source, ...]
    loose: Profile | None


@dataclass(frozen=True)
class Selection:
    route: str
    graphics: int
    compute: int
    data: bytes | Plan


def link(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, 'st_file_attributes', 0) & 0x400)


def stamp(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_nlink


def locate(root: Path, rel: str):
    need(rel in LIMITS or rel in SIDECARS, 'unexpected-path')
    path = root
    root_stat = path.lstat()
    need(stat.S_ISDIR(root_stat.st_mode) and not link(root_stat), 'root')
    for chunk in rel.split('/'):
        path = path / chunk
        try:
            info = path.lstat()
        except FileNotFoundError:
            return None
        need(not link(info), 'link')
        if path != root/rel:
            need(stat.S_ISDIR(info.st_mode), 'parent')
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'file')
    return path, info


def read(root, rel):
    item = locate(root, rel)
    if item is None:
        return None
    path, before = item
    limit = LIMITS[rel]
    need(0 < before.st_size <= limit, 'input-size')
    with path.open('rb') as f:
        current = os.fstat(f.fileno())
        # Do not compare CRT inode numbers across Windows stat backends.
        need(stat.S_ISREG(current.st_mode) and current.st_size == before.st_size, 'changed')
        data = f.read(limit+1)
        need(len(data) == before.st_size and stamp(current) == stamp(os.fstat(f.fileno())), 'changed')
    need(stamp(before) == stamp(path.lstat()), 'changed')
    return data


def no_journal(root):
    need(all(locate(root, name) is None for name in SIDECARS), 'sidecar')


def select(root, release, ownership):
    """Simulated ownership is a separate prerequisite, never a registration."""
    need(ownership == 'clear', 'registration-unknown' if ownership != 'existing' else 'already-managed')
    need(isinstance(release, Release), 'no-profile')
    exe = read(root, EXE)
    need(exe is not None and digest(exe) == release.exe, 'executable')
    marker = read(root, BUILD)
    need(marker is not None and digest(marker) == release.revision, 'revision')
    no_journal(root)
    data = read(root, DB)
    no_journal(root)
    chosen = None
    if data is not None:
        sha = digest(data)
        matching = [x for x in release.ready if x.sha == sha]
        need(len(matching) == 1, 'unapproved-sodb')
        record = matching[0]
        need(min(record.graphics, record.compute) >= 0 and 0 < record.graphics+record.compute <= 192,
             'invalid-scope')
        chosen = Selection('sodb', record.graphics, record.compute, data)
        # Prefer the approved graphics-bearing SODB. No loose file has
        # been opened. A compute-only asset is never labeled graphics-ready.
        if chosen.graphics or release.loose is None:
            return chosen
    if release.loose is None:
        raise Blocked('no-verified-input')
    need(release.loose.build == marker, 'profile-build')
    lib = read(root, LIB)
    if lib is None:
        if chosen:
            return chosen
        raise Blocked('missing-library' if locate(root, CACHE) else 'no-verified-input')
    cache = read(root, CACHE)
    try:
        plan = resolve(release.loose, marker, [lib], cache)
    except ValueError as exc:
        raise Blocked('loose-'+str(exc)) from exc
    graphics, compute = len(plan.draws), len(plan.compute)
    if chosen:
        # Counts cannot prove inclusion. Only this fixture's complete,
        # independently pinned compute inventory may displace a CS-only file.
        total_cs = sum(f == 5 for _, f, _ in release.loose.inventory)
        if (not graphics or compute != total_cs or compute != chosen.compute or
                frozenset(digest(b) for _, b in plan.compute) != record.compute_hashes):
            return chosen
    need(graphics+compute > 0, 'no-resolved-entries')
    return Selection('loose', graphics, compute, plan)
