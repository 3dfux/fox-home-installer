"""HA Supervisor ingress only; explicit local installation, no HA API."""
import hmac
import json
import re
import secrets
import tempfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit
from updater import install, activate, fetch_release, locked, atomic, no_symlink, valid, verify_installed, MAX
from scene_pack import install_scene, validate as validate_scene, LIMIT
from catalog import fetch_catalog, fetch_catalog_runtime, version_key
from asset_catalog import asset_credentials, fetch_asset_catalog, download_scene

APP = Path(__file__).resolve().parent
CORE = Path('/homeassistant/www/fox-core')
HOUSE = Path('/homeassistant/www/fox-home/house')
CSRF = secrets.token_urlsafe(32)

def ensure_loader(root):
    with locked(root):
        dst = root / 'fox-loader-development.js'
        no_symlink(dst)
        source = (APP / dst.name).read_bytes()
        if dst.exists():
            if dst.read_bytes() != source:
                raise ValueError('Existing development loader differs; not overwritten')
        else:
            atomic(dst, source)

def local_status(root, options):
    """Report only validated installed versions and the active development pointer."""
    installed = []
    active = None
    invalid = False
    parent = root/'releases'/'development'
    try:
        no_symlink(parent)
        if parent.is_dir():
            for idx, dest in enumerate(parent.iterdir()):
                if idx >= 512:
                    break
                try:
                    version_key(dest.name)
                    verify_installed(dest,'development',dest.name)
                    installed.append(dest.name)
                except (ValueError, KeyError, OSError, TypeError):
                    continue
        p = root/'development.json'
        no_symlink(p)
        if p.exists():
            if not p.is_file() or p.stat().st_size > 8192:
                raise ValueError('Invalid pointer')
            obj = json.loads(p.read_bytes())
            version = obj.get('version')
            if obj != {'schema':1,'channel':'development','version':version,'entry':f'releases/development/{version}/fox-home-card.mjs'} or version not in installed:
                raise ValueError('Invalid pointer')
            active = version
    except (ValueError, KeyError, OSError, TypeError, AttributeError):
        invalid = True
    return {'active':active,'installed':sorted(installed,key=version_key,reverse=True),'pointer_invalid':invalid,
            'configured':bool(options.get('repo') and options.get('github_token')),
            'assets_configured':all(asset_credentials(options))}

def execute(action, headers, body, options, core=CORE, house=HOUSE):
    version = headers.get('X-FOX-Version','')
    digest = headers.get('X-FOX-SHA256','')
    if action == 'status':
        return dict(local_status(core,options),message='Local development status')
    if action == 'catalog':
        versions = fetch_catalog(options)
        return dict(local_status(core,options),versions=versions,message='Distribution checked')
    if action == 'catalog-stage':
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'runtime.zip'
            p.write_bytes(fetch_catalog_runtime(options,version,digest))
            install(core,p,digest,'development',version,False)
        ensure_loader(core)
        return dict(local_status(core,options),message='Verified and staged '+version+'. Activate explicitly below.')
    if action == 'activate':
        valid('development', version)
        ensure_loader(core)
        activate(core, 'development', version)
        return dict(local_status(core,options),message='Activated ' + version)
    if action in ('core','fetch'):
        valid('development', version)
        if not re.fullmatch(r'[0-9A-Fa-f]{64}', digest):
            raise ValueError('Enter the separately supplied SHA-256')
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'runtime.zip'
            if action == 'fetch':
                repo = options.get('repo','')
                if not repo:
                    raise ValueError('Configure a distribution repository in app options first')
                fetch_release(repo,'development',version,options.get('github_token',''),p)
            else:
                p.write_bytes(body)
            install(core,p,digest,'development',version,False)
        ensure_loader(core)
        return dict(local_status(core,options),message='Verified and staged ' + version + '. Activate explicitly below.')
    if action == 'asset-catalog':
        # Parts/hashes are validated server-side; only selection metadata goes to the UI.
        entries=[{k:r[k] for k in ('scene','sha256','size','notes')} for r in fetch_asset_catalog(options)]
        return {'scenes':entries,'message':'Private house catalog checked'}
    if action == 'asset-install':
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'scene.zip'
            download_scene(options,version,digest,p)
            # Refuse a valid archive with a different scene ID.
            if validate_scene(p,digest)[0]!=version:
                raise ValueError('Scene ID does not match catalog')
            result=install_scene(house,p,digest)
        return dict(result,message='Verified scene installed. Copy the starter into a NEW manual card.')
    if action == 'scene':
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'scene.zip'
            p.write_bytes(body)
            result = install_scene(house,p,digest)
        return dict(result, message='Verified scene installed. Copy the starter into a NEW manual card.')
    raise ValueError('Unknown operation')

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(90)
    def log_message(self, *_):
        pass
    def allowed(self):
        return self.client_address[0] == '172.30.32.2'
    def send(self, code, payload, mime='application/json'):
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'nonce-" + CSRF + "'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(payload)
    def reply(self,code,obj):
        self.send(code,json.dumps(obj).encode())
    def do_GET(self):
        if not self.allowed(): return self.reply(403,{'message':'Ingress only'})
        if urlsplit(self.path).path not in ('','/'): return self.reply(404,{'message':'Not found'})
        self.send(200,(APP/'wizard.html').read_text().replace('__FOX_NONCE__',CSRF).encode(),'text/html; charset=utf-8')
    def do_POST(self):
        if not self.allowed() or not hmac.compare_digest(self.headers.get('X-FOX-CSRF',''),CSRF):
            return self.reply(403,{'message':'Ingress session required'})
        action = urlsplit(self.path).path.strip('/')
        if action not in ('core','fetch','scene','activate','status','catalog','catalog-stage','asset-catalog','asset-install'):
            return self.reply(404,{'message':'Not found'})
        try:
            if self.headers.get('Transfer-Encoding') or self.headers.get('Content-Type') != 'application/octet-stream':
                raise ValueError('Invalid upload format')
            size = int(self.headers.get('Content-Length','-1'))
            limit = LIMIT if action == 'scene' else MAX if action == 'core' else 0
            if not 0 <= size <= limit: raise ValueError('Invalid upload size')
            body = self.rfile.read(size)
            if len(body) != size: raise ValueError('Incomplete upload')
            result = execute(action,self.headers,body,self.server.options)
            return self.reply(200,result)
        except (ValueError, KeyError) as err:
            # Only bounded local validation messages; never print request headers/body.
            return self.reply(400,{'message':str(err)[:160] if type(err) is ValueError else 'Invalid package'})
        except Exception:
            return self.reply(400,{'message':'Installation failed. Verify the ZIP, permissions and repository settings.'})

def serve(options):
    with HTTPServer(('0.0.0.0',8099),Handler) as server:
        server.options = options
        server.serve_forever()
