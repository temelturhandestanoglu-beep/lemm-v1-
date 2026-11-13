"""Shared byte snapshots and observed PowerShell identity for download evidence."""
from pathlib import Path
import hashlib
import json
import subprocess


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def file_sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def template_snapshot(path):
    raw = Path(path).read_bytes()
    text = raw.decode('ascii')
    require(text.count('__MANIFEST_SHA256__') == 1, 'Joiner template must have exactly one manifest pin')
    return raw


def render_joiner(template, manifest_sha256):
    text = template.decode('ascii').replace('\r\n', '\n')
    return text.replace('__MANIFEST_SHA256__', manifest_sha256).replace('\n', '\r\n').encode('ascii')


def powershell_identity(path):
    """Ask the selected executable for its version and hash its actual host/engine."""
    requested = Path(path).resolve(strict=True)
    command = [str(requested), '-NoProfile', '-NonInteractive', '-Command',
               "$ErrorActionPreference = 'Stop'; [ordered]@{ "
               "version = $PSVersionTable.PSVersion.ToString(); "
               "edition = [string]$PSVersionTable.PSEdition; "
               "platform = [string]$PSVersionTable.Platform; "
               "executable = [Environment]::ProcessPath; "
               "engine_assembly = [System.Management.Automation.PSObject].Assembly.Location "
               "} | ConvertTo-Json -Compress"]
    run = subprocess.run(command, capture_output=True, text=True, timeout=30)
    require(run.returncode == 0, 'Cannot observe actual PowerShell tool identity: ' + run.stdout + run.stderr)
    observed = json.loads(run.stdout)
    keys = {'version', 'edition', 'platform', 'executable', 'engine_assembly'}
    require(type(observed) is dict and set(observed) == keys
            and all(type(value) is str and value for value in observed.values()),
            'Incomplete actual PowerShell tool identity')
    executable = Path(observed['executable']).resolve(strict=True)
    engine = Path(observed['engine_assembly']).resolve(strict=True)
    require(executable == requested, 'Selected PowerShell tool is not the observed process executable')
    observed.update(executable=str(executable), executable_sha256=file_sha256(executable),
                    engine_assembly=str(engine), engine_sha256=file_sha256(engine))
    return observed
