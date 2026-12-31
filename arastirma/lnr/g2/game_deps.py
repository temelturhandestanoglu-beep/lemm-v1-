"""Pinned offline Neverball test build. No system installation or game profiles."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess as sp
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from urllib.parse import quote

G2 = Path(__file__).resolve().parent
WORK = G2/".work"
ROOT = WORK/"game"
REV = "284c53808bd5fc29bc31f4adc6a55583f58d693f"
TREE = "59c0b5bab43ef355c7358241a1d44872f2e45228d66a1d6c5e2e048bbf9b0b83"
REPO = "Neverball/neverball"


def private(path):
    path = Path(path).absolute()
    if WORK.is_symlink() or path.is_symlink() or not path.resolve().is_relative_to(WORK.resolve()):
        raise ValueError("Expected isolated .work path")
    return path


def fetch(url, path, check, offline):
    path = private(path)
    if path.is_file():
        if not check(path.read_bytes()):
            raise ValueError(f"Cached bytes do not match pin: {path.name}")
        return
    if offline:
        raise FileNotFoundError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = sp.check_output(["curl", "-q", "--fail", "--silent", "--show-error",
                            "--proto", "=https", "--location", "--retry", "3",
                            "--max-time", "60", url])
    if not check(data):
        raise ValueError(f"Downloaded bytes do not match pin: {path.name}")
    with path.open("xb") as f:
        f.write(data)


def selected(tree):
    if tree["sha"] != REV or tree["truncated"]:
        raise ValueError("Unpinned or incomplete source tree")
    allowed = {"ball", "putt", "share", "Makefile", "LICENSE.md", "README.md",
               "neverball-build.txt", "neverball-version.txt", "scripts", "mk"}
    entries = {}
    for f in tree["tree"]:
        name = f["path"]
        if f["type"] != "blob":
            continue
        if name.split("/")[0] not in allowed and not name.startswith(("doc/legal/", "data/")):
            continue
        if name.startswith(("data/bgm/", "data/snd/")) or name.lower().endswith(
                (".ogg", ".mp3", ".wav", ".opus", ".flac")):
            continue
        entries[name] = f["sha"]
    return entries


def tree_hash(data):
    names = json.dumps(selected(json.loads(data)), sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(names.encode()).hexdigest()


def acquire(root, offline=False):
    root = private(root)
    root.mkdir(parents=True, exist_ok=True)
    tree = root/"tree.json"
    fetch(f"https://api.github.com/repos/{REPO}/git/trees/{REV}?recursive=1",
          tree, lambda data: tree_hash(data) == TREE, offline)
    entries = selected(json.loads(tree.read_bytes()))
    debs = json.loads((G2/"game-debian.json").read_bytes())

    def blob(item):
        name, sha = item
        fetch(f"https://raw.githubusercontent.com/{REPO}/{REV}/{quote(name)}",
              root/"upstream"/name, lambda b: hashlib.sha1(
                  f"blob {len(b)}\0".encode()+b).hexdigest() == sha, offline)

    def package(item):
        name, meta = item
        package = root/"cache"/(name+".deb")
        fetch("https://deb.debian.org/debian/"+meta["Filename"], package,
              lambda b: hashlib.sha256(b).hexdigest() == meta["SHA256"], offline)
        return package

    with ThreadPoolExecutor(10) as pool:
        packages = list(pool.map(package, debs.items()))
        list(pool.map(blob, entries.items()))
    actual = {p.relative_to(root/"upstream").as_posix() for p in (root/"upstream").rglob("*")
              if p.is_file() or p.is_symlink()}
    if actual != entries.keys():
        raise ValueError("Unexpected upstream files")
    return packages


def sdk(root, packages):
    # Extract headers, the two private executables and SDL runtime only.
    # No postinstall scripts, package manager writes or external symlinks.
    lib = "usr/lib/x86_64-linux-gnu/"
    for package in packages:
        with sp.Popen(["dpkg-deb", "--fsys-tarfile", package], stdout=sp.PIPE) as proc:
            with tarfile.open(mode="r|", fileobj=proc.stdout) as archive:
                for member in archive:
                    name = member.name.removeprefix("./")
                    if not (name.startswith("usr/include/") or name in ("usr/bin/Xvfb", "usr/bin/xdotool")
                            or (name.startswith(lib) and ".so" in name)):
                        continue
                    target = root/"sdk"/name
                    if member.issym():
                        dest = (target.parent/member.linkname).resolve()
                        if not dest.is_relative_to((root/"sdk").resolve()):
                            raise ValueError("Unexpected SDK link")
                        if not dest.is_file():
                            continue
                        if not target.exists():
                            private(target).symlink_to(member.linkname)
                        if not target.is_symlink() or os.readlink(target) != member.linkname:
                            raise ValueError(f"Bad SDK symlink {name}")
                    elif member.isfile():
                        target = private(target)
                        data = archive.extractfile(member).read()
                        if target.exists():
                            if target.read_bytes() != data:
                                raise ValueError(f"SDK file changed: {name}")
                        else:
                            target.parent.mkdir(parents=True, exist_ok=True)
                            with target.open("xb") as f:
                                f.write(data)
                            target.chmod(member.mode & 0o755)
            proc.stdout.read()
            if proc.wait():
                raise RuntimeError("dpkg-deb failed")


def env(root, home):
    root, home = private(root), private(home)
    e = os.environ.copy()
    # Retain DISPLAY and the desktop's authentication path in interactive mode.
    if e.get("DISPLAY") and not e.get("XAUTHORITY"):
        e["XAUTHORITY"] = str(Path.home()/".Xauthority")
    prefix = root/"sdk/usr"
    lib = prefix/"lib/x86_64-linux-gnu"
    inc = prefix/"include"
    for name, items in {"PATH": [prefix/"bin"], "CPATH": [inc, inc/"SDL2", inc/"x86_64-linux-gnu"],
                        "LIBRARY_PATH": [lib], "LD_LIBRARY_PATH": [lib]}.items():
        e[name] = os.pathsep.join([*map(str, items)] + ([e[name]] if e.get(name) else []))
    for name, path in {"HOME": home, "TMPDIR": home/"tmp", "XDG_CACHE_HOME": home/"cache",
                       "XDG_CONFIG_HOME": home/"config", "XDG_DATA_HOME": home/"data"}.items():
        private(path).mkdir(parents=True, exist_ok=True, mode=0o700)
        e[name] = str(path)
    if not e.get("XDG_RUNTIME_DIR"):
        path = private(home/"runtime")
        path.mkdir(exist_ok=True, mode=0o700)
        e["XDG_RUNTIME_DIR"] = str(path)
    e.update(SDL_AUDIODRIVER="dummy", GIT_CEILING_DIRECTORIES=str(WORK.resolve()))
    return e


def build(root, tree, ldflags=""):
    root, tree = private(root), private(tree)
    if tree == root/"upstream":
        raise ValueError("Build only in a copy")
    if not tree.exists():
        shutil.copytree(root/"upstream", tree)
    e = env(root, root/"builder")
    e["GIT_CEILING_DIRECTORIES"] = str(tree.parent.resolve())
    # This upstream revision leaves one extern undefined in fetch_null.c.
    stub = private(tree/"offline.c")
    expected = "unsigned long FETCH_EVENT = ~0UL;\n"
    if stub.exists() and stub.read_text() != expected:
        raise ValueError("Foreign offline stub")
    if not stub.exists():
        stub.write_text(expected)
    sp.run(["cc", "-c", "offline.c", "-o", "offline.o"], cwd=tree, env=e, check=True)
    flags = ["BUILD=release", "ENABLE_FETCH=0", "ENABLE_NLS=0",
             "SDL_CPPFLAGS=-D_REENTRANT", "SDL_LIBS=-lSDL2", "PNG_CPPFLAGS=",
             "PNG_LIBS=-l:libpng16.so.16", "JPEG_CPPFLAGS=", "JPEG_LIBS=-l:libjpeg.so.62",
             "OGL_LIBS=-l:libGL.so.1", "OGG_LIBS=-l:libvorbisfile.so.3"]
    log = private(tree/("build-"+secrets.token_hex(4)+".log"))
    with log.open("xb") as f:
        for targets in [["neverball", "LDFLAGS=offline.o "+str(ldflags)]] + (
                [["sols"]] if tree == root/"stock" else []):
            code = sp.call(["make", "-j2", *flags, *targets], cwd=tree, env=e, stdout=f, stderr=f)
            if code:
                raise RuntimeError(f"Neverball build failed ({code}), see {log}")
    return tree/"neverball"


def ensure(root=ROOT, offline=False):
    root = private(root)
    packages = acquire(root, offline)
    sdk(root, packages)
    stock = root/"stock"
    if stock.exists():
        # Existing stock source and visual data must still match the pinned cache.
        for src in (root/"upstream").rglob("*"):
            if src.is_file():
                dest = private(stock/src.relative_to(root/"upstream"))
                if not dest.is_file() or dest.read_bytes() != src.read_bytes():
                    raise ValueError(f"Stock copy changed: {dest.name}")
    build(root, stock)
    return stock


@contextmanager
def display(environment, path, w, h):
    """Yield a distinct X11 environment. Never fall back to the user's desktop."""
    path = private(path)
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not (1 <= w <= 4096 and 1 <= h <= 4096):
        raise ValueError("Xvfb dimensions")
    server = None
    authority = private(path/("xauth-"+secrets.token_hex(10)))
    fd = os.open(authority, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    inode = os.fstat(fd).st_ino
    os.close(fd)
    e = dict(environment, XAUTHORITY=str(authority), LIBGL_ALWAYS_SOFTWARE="1",
             LP_NUM_THREADS="2", SDL_VIDEODRIVER="x11")
    log = private(path/("xvfb-"+secrets.token_hex(4)+".log"))
    try:
        with log.open("xb") as f:
            for attempt in range(8):
                number = 150 + secrets.randbelow(5000)
                if Path(f"/tmp/.X11-unix/X{number}").exists() or Path(f"/tmp/.X{number}-lock").exists():
                    continue
                e["DISPLAY"] = f":{number}"
                # A private authority record. Cookie never enters argv, stdout or logs.
                sp.run(["xauth", "-q", "-f", str(authority)], env=e, text=True, stderr=sp.DEVNULL,
                       input=f"add :{number} . {secrets.token_hex(16)}\n", check=True)
                inode = authority.stat().st_ino
                server = sp.Popen(["Xvfb", e["DISPLAY"], "-nolisten", "tcp", "-auth", str(authority),
                                   "-screen", "0", f"{w}x{h}x24", "-noreset"],
                                  env=e, stdout=f, stderr=f, cwd=path)
                for _ in range(100):
                    if server.poll() is not None:
                        break
                    result = sp.run(["xdotool", "getdisplaygeometry"], env=e,
                                    capture_output=True, timeout=2)
                    if result.returncode == 0 and result.stdout.split() == [str(w).encode(), str(h).encode()]:
                        yield e
                        return
                    time.sleep(.05)
                if server.poll() is None:
                    break
        raise RuntimeError(f"Private Xvfb unavailable, see {log}")
    finally:
        if server and server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except sp.TimeoutExpired:
                server.kill()
                server.wait()
        if authority.exists() and authority.lstat().st_ino == inode:
            authority.unlink()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    print(ensure(ROOT, args.offline))
