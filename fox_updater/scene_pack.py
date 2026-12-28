"""Install immutable, separately verified scene packs; never import executable files."""
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path
from updater import locked, no_symlink, sha

LIMIT = 64 * 1024 * 1024
BASE = 'www/fox-home/house/'
SCENE = re.compile(r'[a-z0-9][a-z0-9-]{0,62}-v[0-9]{1,6}')
ASSETS = {'scene-manifest.json', 'relight-v3/AgX-64.png'} | {
    f'{s}-{t}.webp' for s in ('summer', 'winter') for t in ('day', 'night')
} | {f'relight-v3/{s}-{t}.png' for s in ('summer', 'winter')
     for t in ('atlas', 'coverage', 'christmas')}
NOTES = {'GEOMETRY-NOTES.md', 'UPDATE.md', 'SHA256SUMS'}

def validate(path, digest):
    if not re.fullmatch(r'[0-9a-fA-F]{64}', digest) or path.stat().st_size > LIMIT or sha(path.read_bytes()) != digest.lower():
        raise ValueError('Scene ZIP SHA-256 mismatch/size')
    with zipfile.ZipFile(path) as z:
        members = z.infolist()
        names = {i.filename for i in members}
        if len(members) != len(names) or len(members) > 32 or sum(i.file_size for i in members) > LIMIT:
            raise ValueError('Invalid scene ZIP size/member list')
        if any(i.is_dir() or stat.S_IFMT(i.external_attr >> 16) not in (0, stat.S_IFREG) for i in members):
            raise ValueError('Invalid scene member type')
        ids = {n[len(BASE):].split('/')[0] for n in names if n.startswith(BASE)}
        if len(ids) != 1 or not SCENE.fullmatch(next(iter(ids))):
            raise ValueError('Expected one versioned house scene')
        scene = ids.pop()
        prefix = BASE + scene + '/'
        expected = {prefix + a for a in ASSETS}
        starters = {n for n in names if re.fullmatch(r'[a-z0-9-]+-card\.yaml', n)}
        if len(starters) > 1 or not expected <= names or 'SHA256SUMS' not in names or names - expected - NOTES - starters:
            raise ValueError('Unexpected or missing scene files')
        data = {n: z.read(n) for n in names}
    sums = {}
    for line in data.pop('SHA256SUMS').decode('utf-8').splitlines():
        match = re.fullmatch(r'([a-f0-9]{64})  (.+)', line)
        if not match or match[2] in sums:
            raise ValueError('Invalid scene checksum list')
        sums[match[2]] = match[1]
    if set(sums) != set(data) or any(sha(v) != sums[k] for k, v in data.items()):
        raise ValueError('Scene member checksum mismatch')
    assets = {n[len(prefix):]: data[n] for n in expected}
    manifest = json.loads(assets['scene-manifest.json'])
    if not isinstance(manifest, dict) or manifest.get('schema') != 1 or manifest.get('layout') != 'relight-v3':
        raise ValueError('Unsupported scene manifest')
    slots = manifest.get('light_slots')
    if not isinstance(slots, list) or not 1 <= len(slots) <= 64 or any(not isinstance(s,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', s) for s in slots) or len(set(slots)) != len(slots):
        raise ValueError('Invalid light slots')
    for n, b in assets.items():
        if n.endswith('.png') and not b.startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError('Invalid PNG')
        if n.endswith('.webp') and not (b[:4] == b'RIFF' and b[8:12] == b'WEBP'):
            raise ValueError('Invalid WebP')
    starter = data[next(iter(starters))].decode('utf-8') if starters else ''
    if len(starter) > 32768:
        raise ValueError('Starter configuration too large')
    return scene, assets, starter

def install_scene(root, path, digest):
    scene, assets, starter = validate(path, digest)
    with locked(root):
        dest = root / scene
        no_symlink(dest)
        if dest.exists():
            if not dest.is_dir():
                raise ValueError('Scene path is not a directory')
            existing = set()
            for item in dest.rglob('*'):
                no_symlink(item)
                if item.is_file():
                    existing.add(item.relative_to(dest).as_posix())
            if existing != set(assets) or any((dest / k).read_bytes() != v for k,v in assets.items()):
                raise ValueError('Scene version exists with different content')
        else:
            stage = Path(tempfile.mkdtemp(dir=root, prefix='.scene-'))
            try:
                for k,v in assets.items():
                    target = stage / k
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(v)
                    target.chmod(0o644)
                stage.chmod(0o755)
                os.rename(stage, dest)
            finally:
                if stage.exists():
                    shutil.rmtree(stage)
    return {'scene_base': '/local/fox-home/house/' + scene, 'starter': starter}
