"""Generic loader. Download only a named, pinned private package, never arbitrary code."""
import base64
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

MAX_BYTES=262144
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def load_pin(path):
    pin=json.loads(path.read_text())
    if (not re.fullmatch(r"\d+\.\d+\.\d+",pin.get("version",""))
            or not re.fullmatch(r"[a-f0-9]{64}",pin.get("sha256",""))):
        raise ValueError("Invalid release pin")
    return pin

def verify(data,pin):
    if len(data)>MAX_BYTES or hashlib.sha256(data).hexdigest()!=pin["sha256"]:
        raise ValueError("Manager archive checksum mismatch")
    return data

def fetch(options,pin,opener=None):
    repo,token=options.get("repo"),options.get("github_token")
    if (not isinstance(repo,str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo)
            or any(part in (".","..") for part in repo.split("/"))
            or not isinstance(token,str) or not token or any(c in token for c in "\r\n")):
        raise ValueError("Private release repository/token required")
    name=f'fox-energy-manager-{pin["version"]}.zip'
    request=Request(f"https://api.github.com/repos/{repo}/contents/manager/{name}?ref=main",
                    headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json",
                             "X-GitHub-Api-Version":"2022-11-28"},method="GET")
    with (opener or build_opener(ProxyHandler({}),NoRedirect())).open(request,timeout=20) as r:
        raw=r.read(2*MAX_BYTES+1)
    if len(raw)>2*MAX_BYTES:
        raise ValueError("Response too large")
    obj=json.loads(raw)
    if obj.get("encoding")!="base64" or obj.get("name")!=name:
        raise ValueError("Unexpected package response")
    return verify(base64.b64decode("".join(obj["content"].split()),validate=True),pin)

def stage(options,pin,cache,opener=None):
    name=f'fox-energy-manager-{pin["version"]}.zip'
    file=cache/name
    if file.is_file():
        try:
            with file.open("rb") as f:
                verify(f.read(MAX_BYTES+1),pin)
            return file
        except ValueError:
            pass
    data=fetch(options,pin,opener)
    cache.mkdir(parents=True,exist_ok=True)
    tmp=cache/(name+".tmp")
    with tmp.open("wb") as f:
        f.write(data)
    os.replace(tmp,file)
    return file

def main():
    try:
        options=json.loads(Path("/data/options.json").read_text())
        if options.get("enabled") is not True:
            print("FOX Energy Manager: observation disabled",flush=True)
            return 0
        pin=load_pin(Path(__file__).with_name("release.json"))
        package=stage(options,pin,Path("/data/manager-cache"))
        sys.path.insert(0,str(package))
        from energy_backend.manager import run
        # The private runtime receives options without the download credential.
        options.pop("github_token",None)
        return run(options,os.environ.get("SUPERVISOR_TOKEN"))
    except Exception:
        print("FOX Energy Manager: verified package unavailable or invalid configuration",file=sys.stderr)
        return 2

if __name__=="__main__":
    sys.exit(main())
