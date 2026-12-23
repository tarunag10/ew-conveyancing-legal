"""Install the tracked HEAD snapshot into a selected local Codex home and verify its files."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
try:
    import tomllib
except ImportError:
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
MARKET = 'conveyancing-legal-skill'
NAME = 'ew-conveyancing-legal'


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def install(home):
    import hashlib

    def signature(path):
        data = path.read_bytes()
        return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data, usedforsecurity=False).hexdigest().encode()

    home = home.expanduser().resolve()
    if home.is_relative_to(ROOT):
        raise ValueError('Keep the local Codex home outside the repository')
    tree = git('rev-parse', 'HEAD^{tree}').decode().strip()
    files = {}
    executable = set()
    for record in git('ls-tree', '-rz', tree).split(b'\0'):
        if not record:
            continue
        meta, name = record.split(b'\t', 1)
        mode, kind, sha = meta.split()
        if kind != b'blob' or mode not in (b'100644', b'100755'):
            raise ValueError('Refusing non-regular plugin entry')
        files[name.decode()] = sha
        if mode == b'100755':
            executable.add(name.decode())
    env = dict(os.environ, CODEX_HOME=str(home))

    def codex(*args):
        subprocess.run(['codex', 'plugin', *args], env=env, check=True, cwd=ROOT)

    config = home / 'config.toml'
    settings = tomllib.loads(config.read_text()) if config.exists() else {}
    entry = settings.get('marketplaces', {}).get(MARKET, {})
    parent = home / 'local-plugin-sources' / NAME
    source = parent / tree
    previous = Path(entry['source']) if entry else None
    if previous and previous != source and (entry.get('source_type') != 'local' or
                                            previous.exists() and previous.parent != parent):
        raise ValueError('Existing independent marketplace source found. Preserve it and review before switching.')
    parent.mkdir(parents=True, exist_ok=True)
    if not source.exists():
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            # Materialise committed regular files only. Never copy .git or private worktree data.
            with subprocess.Popen(['git', 'cat-file', '--batch'], cwd=ROOT, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE) as batch:
                for name, sha in files.items():
                    batch.stdin.write(sha + b'\n')
                    batch.stdin.flush()
                    obj, kind, size = batch.stdout.readline().split()
                    if obj != sha or kind != b'blob':
                        raise ValueError('Unexpected git object')
                    target = Path(tmp) / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(batch.stdout.read(int(size)))
                    if batch.stdout.read(1) != b'\n':
                        raise ValueError('Incomplete plugin file')
                    if name in executable:
                        target.chmod(0o755)
                batch.stdin.close()
            if batch.returncode:
                raise ValueError('Cannot materialise plugin')
            Path(tmp).rename(source)
    check_files(source, files, signature)
    manifest = json.loads((source / '.codex-plugin/plugin.json').read_text())
    if manifest['name'] != NAME:
        raise ValueError('Unexpected plugin')
    cache = home / 'plugins/cache' / MARKET / NAME / manifest['version']
    if cache.is_symlink():
        raise ValueError('Unexpected linked cache')
    if cache.exists():
        backup = Path(tempfile.mkdtemp(prefix='previous-', dir=parent)) / 'cache'
        shutil.copytree(cache, backup, symlinks=True)
    if previous != source:
        if previous:
            codex('marketplace', 'remove', MARKET)
        try:
            codex('marketplace', 'add', str(source))
        except subprocess.CalledProcessError:
            if previous and previous.is_dir():
                codex('marketplace', 'add', str(previous))
            raise
    codex('add', NAME + '@' + MARKET)
    check_files(cache, files, signature)
    print(json.dumps(dict(tree=tree, files=len(files), installed=str(cache), version=manifest['version'])))


def check_files(root, files, signature):
    present = {str(p.relative_to(root)) for p in root.rglob('*') if not p.is_dir()}
    if present != set(files):
        raise ValueError('Unexpected plugin inventory: ' + str(sorted(present ^ set(files))[:5]))
    for name, sha in files.items():
        path = root / name
        if path.is_symlink() or signature(path) != sha:
            raise ValueError('Plugin content mismatch: ' + name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path, default=Path(os.environ.get('CODEX_HOME', '~/.codex')))
    install(parser.parse_args().home)
