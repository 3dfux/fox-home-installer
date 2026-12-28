import json,tempfile
from pathlib import Path
from updater import install,activate,fetch_release,atomic,no_symlink,locked
o=json.loads(Path('/data/options.json').read_text())
root=Path('/homeassistant/www/fox-core')
if o['operation']=='wizard':
 from wizard import serve
 serve(o);raise SystemExit(0)
if o['operation']=='inspect':
 print('FOX release pointers:', [p.name for p in root.glob('*.json')]);raise SystemExit(0)
if o['operation']=='fetch':
 with tempfile.TemporaryDirectory() as d:
  p=Path(d)/'release.zip'
  fetch_release(o['repo'],o['channel'],o['version'],o['github_token'],p)
  install(root,p,o['sha256'],o['channel'],o['version'],o['activate'])
elif o['operation']=='activate':activate(root,o['channel'],o['version'])
else:raise ValueError('Invalid operation')
with locked(root):
 for name in ('fox-loader.js','fox-loader-development.js'):
  dest=root/name;no_symlink(dest)
  if not dest.exists():atomic(dest,(Path('/app')/name).read_bytes())
print('FOX operation completed.')
