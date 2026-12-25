"""Resume/checksum-verify public MCV EP01 archives from the assets-only GitHub commit."""
import argparse, hashlib, json, os, re, shutil, urllib.request
from pathlib import Path

# Pin immutable commit rather than a mutable branch: files are never trusted by name.
ASSET_COMMIT="2947f131839cb2c14004d7121c5a3ec21983900a"
BASE="https://raw.githubusercontent.com/hasstysupport-cpu/MCV-Anime-Engine/"+ASSET_COMMIT+"/"
EXPECTED={
 "project":("MCV_Khof_Resume_V2.zip",181964296,"fc5d4db15e50c851a05ca711fc85cbfe24c286b34ebf1c20362fe489e25c5f24"),
 "audio":("MCV_Khof_EP01_Aligned_Audio.zip",36069108,"bf23c5600dbda7427469db54e53258058eef9433f52b5e8947126813980a4791"),
 "recordings":("KHAWF_EP1_all.zip",179065739,"ded024acf2df5846548185022a1e0dcec1a6fd80cfbcc4aab5c775271397c773"),
}
def digest(path, algorithm="sha256", prefix=b""):
    h=hashlib.new(algorithm);h.update(prefix)
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

def valid_part(path, part):
    return path.is_file() and path.stat().st_size==part["bytes"] and digest(path,"sha1",f"blob {part['bytes']}\0".encode())==part["git_blob_sha1"]

def event(message):print("MCV_STATUS "+message,flush=True)
def progress(done,total,detail):
    print("MCV_PROGRESS "+json.dumps(dict(done=done,total=total,detail=detail),ensure_ascii=False),flush=True)

def fetch_archive(key,dest, *, opener=urllib.request.urlopen):
    name,size,sha256=EXPECTED[key];dest=Path(dest).resolve();dest.parent.mkdir(parents=True,exist_ok=True)
    event(f"تنزيل {name} من GitHub")
    if dest.is_file():
        if dest.stat().st_size==size and digest(dest)==sha256:
            progress(size,size,"Verified local archive");return dest
        raise RuntimeError("Existing archive is corrupt; preserve it and choose a new path.")
    with opener(BASE+"manifest.json",timeout=30) as r:m=json.load(r)
    a=m["archives"][key]
    if (a["filename"],a["bytes"],a["sha256"])!=(name,size,sha256):
        raise RuntimeError("GitHub archive metadata mismatch")
    parts=a["parts"]
    if len(parts)==0 or sum(p["bytes"] for p in parts)!=size:
        raise RuntimeError("Invalid part sizes")
    cache=dest.with_name(dest.name+".parts");cache.mkdir(exist_ok=True)
    done=0
    for i,part in enumerate(parts):
        expected=f"ep01/{key}/part-{i:03}.bin"
        if part["path"]!=expected or not re.fullmatch(r"[a-f0-9]{40}",part["git_blob_sha1"]):raise RuntimeError("Invalid part path or hash")
        f=cache/f"{i:03}.bin"
        if not valid_part(f,part):
            tmp=f.with_suffix(".part");got=0
            with opener(BASE+expected,timeout=90) as r,tmp.open("wb") as o:
                while b:=r.read(1024*1024):
                    got+=len(b)
                    if got>part["bytes"]:raise RuntimeError("GitHub sent oversized part")
                    o.write(b)
                    progress(done+got,size,f"Part {i+1}/{len(parts)} · {(done+got)/2**20:.1f}/{size/2**20:.1f} MiB")
            if not valid_part(tmp,part):raise RuntimeError("GitHub part checksum mismatch")
            tmp.replace(f)
        done+=part["bytes"];progress(done,size,f"Verified part {i+1}/{len(parts)}")
    tmp=dest.with_suffix(dest.suffix+".part")
    with tmp.open("wb") as o:
        for i in range(len(parts)):
            with (cache/f"{i:03}.bin").open("rb") as f:shutil.copyfileobj(f,o,1024*1024)
    if tmp.stat().st_size!=size or digest(tmp)!=sha256:raise RuntimeError("Assembled archive SHA256 mismatch")
    tmp.replace(dest)
    shutil.rmtree(cache)
    print("VERIFIED GITHUB ARCHIVE",dest.name,size,sha256,flush=True)
    return dest

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("key",choices=EXPECTED);p.add_argument("--output",required=True);a=p.parse_args();fetch_archive(a.key,a.output)
