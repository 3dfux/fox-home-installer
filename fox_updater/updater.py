"""Local, explicit FOX release installation. No HA API, no subprocess, no automatic activation."""
import argparse, hashlib, json, os, re, stat, tempfile, zipfile, shutil
from pathlib import Path
from contextlib import contextmanager
import fcntl
import urllib.request, urllib.parse
MAX=20*1024*1024
ALLOWED={'fox-core.mjs','fox-home-card.mjs','manifest.json'}
VER=r'\d+\.\d+\.\d+(?:-dev\.\d+)?'
def sha(b):return hashlib.sha256(b).hexdigest()
def valid(channel,version):
 if channel not in ('development','stable') or not re.fullmatch(VER,version) or ('-dev.' in version)!=(channel=='development'):raise ValueError('Invalid channel/version')
def atomic(path,data):
 fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.fox-')
 try:
  with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fchmod(f.fileno(),0o644);os.fsync(f.fileno())
  os.replace(tmp,path)
 finally:
  if os.path.exists(tmp):os.unlink(tmp)
def no_symlink(path):
 for item in [path,*path.parents]:
  if item.is_symlink():raise ValueError('Symlink in target path')
@contextmanager
def locked(root):
 no_symlink(root);root.mkdir(parents=True,exist_ok=True)
 f=os.open(root/'.update.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
 try:fcntl.flock(f,fcntl.LOCK_EX);yield
 finally:os.close(f)
def pointer(root,channel,version):
 obj={'schema':1,'channel':channel,'version':version,'entry':f'releases/{channel}/{version}/fox-home-card.mjs'}
 no_symlink(root/f'{channel}.json')
 atomic(root/f'{channel}.json',(json.dumps(obj,indent=2)+'\n').encode())
def validate_payload(path,digest,channel,version):
 valid(channel,version)
 if not re.fullmatch(r'[a-fA-F0-9]{64}',digest):raise ValueError('SHA-256 required')
 if path.stat().st_size>MAX or sha(path.read_bytes())!=digest.lower():raise ValueError('Archive SHA-256 mismatch/size')
 with zipfile.ZipFile(path) as z:
  infos=z.infolist()
  if len(infos)!=len(ALLOWED) or {i.filename for i in infos}!=ALLOWED or sum(i.file_size for i in infos)>MAX:raise ValueError('Invalid archive file list/size')
  for i in infos:
   if stat.S_ISLNK(i.external_attr>>16) or i.is_dir():raise ValueError('Invalid archive member')
  data={i.filename:z.read(i) for i in infos}
 m=json.loads(data['manifest.json'])
 if (m.get('schema'),m.get('channel'),m.get('version'))!=(1,channel,version) or set(m.get('files',{}))!=ALLOWED-{'manifest.json'}:raise ValueError('Invalid manifest')
 for name,h in m['files'].items():
  if sha(data[name])!=h:raise ValueError('File digest mismatch')
 return data
def verify_installed(dest,channel,version):
 no_symlink(dest);no_symlink(dest/'manifest.json')
 if not (dest/'manifest.json').is_file() or (dest/'manifest.json').stat().st_size>65536:raise ValueError('Invalid installed manifest size')
 m=json.loads((dest/'manifest.json').read_text())
 if (m.get('schema'),m.get('channel'),m.get('version'))!=(1,channel,version) or set(m.get('files',{}))!=ALLOWED-{'manifest.json'}:raise ValueError('Installed manifest invalid')
 if {p.name for p in dest.iterdir()}!=ALLOWED:raise ValueError('Unexpected installed files')
 for name,h in m['files'].items():
  no_symlink(dest/name)
  if not (dest/name).is_file() or (dest/name).stat().st_size>MAX:raise ValueError('Invalid installed file size')
  if sha((dest/name).read_bytes())!=h:raise ValueError('Installed digest mismatch')
def install(root,path,digest,channel,version,activate=False):
 data=validate_payload(path,digest,channel,version)
 with locked(root):
  parent=root/'releases'/channel;no_symlink(parent);parent.mkdir(parents=True,exist_ok=True);dest=parent/version
  if dest.exists():
   verify_installed(dest,channel,version)
   if any((dest/k).read_bytes()!=v for k,v in data.items()):raise ValueError('Version already exists with different content')
  else:
   staging=Path(tempfile.mkdtemp(dir=parent,prefix='.install-'))
   try:
    for name,payload in data.items():(staging/name).write_bytes(payload)
    staging.chmod(0o755)
    for name in data:(staging/name).chmod(0o644)
    os.rename(staging,dest)
   finally:
    if staging.exists():shutil.rmtree(staging)
  if activate:pointer(root,channel,version)
def activate(root,channel,version):
 valid(channel,version)
 with locked(root):
  verify_installed(root/'releases'/channel/version,channel,version);pointer(root,channel,version)
class SafeRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  u=urllib.parse.urlparse(newurl)
  if u.scheme!='https' or not (u.hostname in ('api.github.com','github.com') or (u.hostname or '').endswith('.githubusercontent.com')):raise ValueError('Untrusted redirect')
  result=super().redirect_request(req,fp,code,msg,headers,newurl)
  if result and u.hostname!='api.github.com':result.remove_header('Authorization')
  return result
def fetch_release(repo,channel,version,token,target):
 valid(channel,version)
 if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):raise ValueError('Invalid repository')
 tag='fox-'+channel+'-'+version;name=tag+'.zip';api='https://api.github.com/repos/'+repo
 opener=urllib.request.build_opener(SafeRedirect());headers={'Accept':'application/vnd.github+json','User-Agent':'FOX-Updater/0.1'}
 if token:headers['Authorization']='Bearer '+token
 with opener.open(urllib.request.Request(api+'/releases/tags/'+tag,headers=headers),timeout=30) as r: release=json.loads(r.read(2*1024*1024))
 if release.get('draft') or bool(release.get('prerelease'))!=(channel=='development'):raise ValueError('Wrong release channel')
 a=[x for x in release.get('assets',[]) if x.get('name')==name]
 if len(a)!=1 or not isinstance(a[0].get('id'),int):raise ValueError('Release artifact missing')
 headers['Accept']='application/octet-stream'
 with opener.open(urllib.request.Request(api+'/releases/assets/'+str(a[0]['id']),headers=headers),timeout=60) as r, target.open('wb') as f:
  data=r.read(MAX+1)
  if len(data)>MAX:raise ValueError('Release too large')
  f.write(data)
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True,type=Path);s=p.add_subparsers(dest='operation',required=True)
 for op in ('install','fetch','activate'):
  a=s.add_parser(op);a.add_argument('channel');a.add_argument('version')
  if op in ('install','fetch'):a.add_argument('--sha256',required=True);a.add_argument('--activate',action='store_true')
  if op=='install':a.add_argument('archive',type=Path)
  if op=='fetch':a.add_argument('--repo',required=True)
 a=p.parse_args()
 if a.operation=='activate':activate(a.root,a.channel,a.version)
 elif a.operation=='install':install(a.root,a.archive,a.sha256,a.channel,a.version,a.activate)
 else:
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'release.zip';fetch_release(a.repo,a.channel,a.version,os.environ.get('FOX_GITHUB_TOKEN'),f);install(a.root,f,a.sha256,a.channel,a.version,a.activate)
 print('FOX operation completed:',a.operation,a.channel,a.version)
if __name__=='__main__':main()
