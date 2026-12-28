"""One explicitly configured private house repository, verified before local scene install."""
import hashlib
import json
from catalog import get_content, CATALOG_LIMIT, HEX
from scene_pack import SCENE, LIMIT
from updater import sha

PART_SIZE = 512 * 1024
MAX_PARTS = LIMIT // PART_SIZE
MAX_SCENES = 32

def asset_credentials(options):
    repo = options.get('asset_repo','')
    # Reuse a scoped read-only release token only when an asset repo was
    # explicitly configured and no separate asset token has been provided.
    return repo, options.get('asset_token','') or options.get('github_token','')

def validate_asset_catalog(raw):
    if len(raw) > CATALOG_LIMIT:
        raise ValueError('Asset catalog too large')
    doc = json.loads(raw)
    if not isinstance(doc,dict) or set(doc) != {'schema','scenes'} or type(doc['schema']) is not int or doc['schema'] != 1:
        raise ValueError('Invalid asset catalog')
    entries = doc['scenes']
    if not isinstance(entries,list) or not 1 <= len(entries) <= MAX_SCENES:
        raise ValueError('Invalid asset catalog size')
    seen = set()
    for entry in entries:
        if not isinstance(entry,dict) or set(entry) != {'scene','sha256','size','parts','notes'}:
            raise ValueError('Invalid asset entry')
        scene = entry['scene']
        if not isinstance(scene,str) or not SCENE.fullmatch(scene) or scene in seen:
            raise ValueError('Invalid or duplicate scene version')
        seen.add(scene)
        if not isinstance(entry['sha256'],str) or not HEX.fullmatch(entry['sha256']) or type(entry['size']) is not int or not 0 < entry['size'] <= LIMIT:
            raise ValueError('Invalid scene digest or size')
        if not isinstance(entry['notes'],str) or len(entry['notes']) > 500:
            raise ValueError('Invalid scene notes')
        parts = entry['parts']
        if not isinstance(parts,list) or not 1 <= len(parts) <= MAX_PARTS:
            raise ValueError('Invalid scene part count')
        total = 0
        for idx, part in enumerate(parts):
            if not isinstance(part,dict) or set(part) != {'size','sha256'} or not isinstance(part['sha256'],str) or not HEX.fullmatch(part['sha256']) or type(part['size']) is not int or not 0 < part['size'] <= PART_SIZE or (idx < len(parts)-1 and part['size'] != PART_SIZE):
                raise ValueError('Invalid scene part')
            total += part['size']
        if total != entry['size']:
            raise ValueError('Scene part size mismatch')
    return sorted(entries,key=lambda r:(r['scene'].rsplit('-v',1)[0],int(r['scene'].rsplit('-v',1)[1])),reverse=True)

def fetch_asset_catalog(options):
    repo,token=asset_credentials(options)
    return validate_asset_catalog(get_content(repo,token,'asset-catalog.json',CATALOG_LIMIT))

def download_scene(options, scene, expected_digest, target):
    if not isinstance(scene,str) or not SCENE.fullmatch(scene) or not isinstance(expected_digest,str) or not HEX.fullmatch(expected_digest):
        raise ValueError('Select a verified scene first')
    entry = next((r for r in fetch_asset_catalog(options) if r['scene']==scene),None)
    if not entry or entry['sha256'] != expected_digest:
        raise ValueError('Scene catalog changed. Check again.')
    repo,token=asset_credentials(options)
    digest=hashlib.sha256()
    # Target is always a new temporary file provided by the caller.
    with target.open('xb') as f:
        for i, part in enumerate(entry['parts']):
            path=f'scenes/{scene}/part-{i:04d}.bin'
            data=get_content(repo,token,path,part['size'])
            if len(data)!=part['size'] or sha(data)!=part['sha256']:
                raise ValueError('Scene download part checksum mismatch')
            digest.update(data)
            f.write(data)
    if digest.hexdigest()!=expected_digest:
        raise ValueError('Scene archive checksum mismatch')
