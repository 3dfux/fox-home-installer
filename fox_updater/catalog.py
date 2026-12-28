"""Private, explicitly configured GitHub distribution catalog. No telemetry."""
import json
import re
import urllib.request
from updater import valid, MAX, SafeRedirect

CATALOG_LIMIT = 256 * 1024
MAX_RELEASES = 256
VERSION = re.compile(r'[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}-dev\.[0-9]{1,6}')
HEX = re.compile(r'[0-9a-f]{64}')
COMMIT = re.compile(r'(?:[0-9a-f]{40}|[0-9a-f]{64})')

def version_key(version):
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise ValueError('Invalid development version')
    valid('development', version)
    return tuple(int(n) for n in re.findall(r'[0-9]+',version))

def validate_catalog(raw):
    if len(raw) > CATALOG_LIMIT:
        raise ValueError('Catalog too large')
    doc = json.loads(raw)
    if not isinstance(doc, dict) or set(doc) != {'schema','channel','versions'} or type(doc['schema']) is not int or doc['schema'] != 1 or doc['channel'] != 'development':
        raise ValueError('Invalid distribution catalog')
    versions = doc['versions']
    if not isinstance(versions, list) or not 1 <= len(versions) <= MAX_RELEASES:
        raise ValueError('Invalid catalog version count')
    seen = set()
    for item in versions:
        if not isinstance(item, dict) or set(item) != {'version','sha256','source_commit','notes'}:
            raise ValueError('Invalid catalog entry')
        key = version_key(item['version'])
        if key in seen:
            raise ValueError('Duplicate catalog version')
        seen.add(key)
        if not isinstance(item['sha256'],str) or not HEX.fullmatch(item['sha256']) or not isinstance(item['source_commit'],str) or not COMMIT.fullmatch(item['source_commit']):
            raise ValueError('Invalid catalog digest/provenance')
        if not isinstance(item['notes'],str) or len(item['notes']) > 1000:
            raise ValueError('Invalid release notes')
    return sorted(versions,key=lambda r:version_key(r['version']),reverse=True)

def get_content(repo, token, path, limit):
    if not isinstance(repo,str) or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo) or any(x in ('.','..') for x in repo.split('/')):
        raise ValueError('Configure a valid distribution repository in app options')
    if not isinstance(token,str) or not token or '\r' in token or '\n' in token:
        raise ValueError('Configure a scoped read-only distribution token in app options')
    # No user-supplied URLs or redirects from the catalog itself.
    url = 'https://api.github.com/repos/' + repo + '/contents/' + path + '?ref=main'
    headers = {'Accept':'application/vnd.github.raw+json','User-Agent':'FOX-Updater/0.3','Authorization':'Bearer '+token}
    opener = urllib.request.build_opener(SafeRedirect())
    try:
        with opener.open(urllib.request.Request(url,headers=headers),timeout=30) as response:
            data = response.read(limit+1)
    except Exception:
        raise ValueError('Distribution unavailable. Check repository and read-only token.') from None
    if len(data) > limit:
        raise ValueError('Distribution file too large')
    return data

def fetch_catalog(options):
    return validate_catalog(get_content(options.get('repo',''),options.get('github_token',''),'catalog.json',CATALOG_LIMIT))

def fetch_catalog_runtime(options, version, expected_digest):
    version_key(version)
    if not isinstance(expected_digest,str) or not HEX.fullmatch(expected_digest):
        raise ValueError('Select a verified catalog release first')
    entry = next((r for r in fetch_catalog(options) if r['version']==version),None)
    if not entry or entry['sha256'] != expected_digest:
        raise ValueError('Catalog changed. Check for updates again.')
    path = 'releases/fox-development-'+version+'.zip'
    return get_content(options.get('repo',''),options.get('github_token',''),path,MAX)
