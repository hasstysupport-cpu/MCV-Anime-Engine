"""Resume/checksum-verify public MCV EP01 archives from the assets-only GitHub commit."""
import argparse, hashlib, json, os, re, shutil, time, random, http.client, urllib.request, urllib.error
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

# Pin immutable commit rather than a mutable branch: files are never trusted by name.
ASSET_COMMIT="2947f131839cb2c14004d7121c5a3ec21983900a"
BASE="https://raw.githubusercontent.com/hasstysupport-cpu/MCV-Anime-Engine/"+ASSET_COMMIT+"/"
BOARD_BASE="https://raw.githubusercontent.com/hasstysupport-cpu/MCV-Anime-Engine/203b6c31ea74283ec8f3d9fe8fdfff50b6fe2ca4/"
EXPECTED={
 "boards":("MCV_Khof_EP01_Boards.zip",199507172,"4edbd768a0b5f53d0f3f131708a55b52383a22e2d6a779f8881b9ab95b197072"),
 "opening":("MCV_Khof_S01_Boards.zip",15101692,"5888059ab6e0f09c3d4684470d0367b06b1d4eefe3f7ad68751cb03f8bb8a350"),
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

RETRYABLE_HTTP={408,425,429,500,502,503,504}
MAX_ATTEMPTS=7

class IncompleteDownload(IOError):
    """A network response ended before the declared immutable part size."""

def retry_after(error):
    header=error.headers.get("Retry-After") if error.headers else None
    if header is None:return 0
    try:return max(0,float(header))
    except (TypeError,ValueError):
        try:
            date=parsedate_to_datetime(header)
            if date.tzinfo is None:date=date.replace(tzinfo=timezone.utc)
            return max(0,(date-datetime.now(timezone.utc)).total_seconds())
        except (TypeError,ValueError,OverflowError):return 0

def with_retry(action, label, *, sleeper=time.sleep, on_wait=None):
    """Retry bounded transient network failures; never retry permissions or invalid data."""
    for attempt in range(1,MAX_ATTEMPTS+1):
        delay_from_server=0
        try:
            return action()
        except urllib.error.HTTPError as error:
            status=error.code
            delay_from_server=retry_after(error)
            error.close()
            if status not in RETRYABLE_HTTP or attempt==MAX_ATTEMPTS:raise
            problem=f"HTTP {status}"
        except (urllib.error.URLError,TimeoutError,ConnectionError,http.client.IncompleteRead,IncompleteDownload) as error:
            # Certificate errors and other permanent TLS/URL problems should not
            # be retried; only temporary network errors qualify.
            if isinstance(error,urllib.error.URLError):
                import ssl
                if isinstance(error.reason,(ssl.SSLError,ValueError)):raise
            if attempt==MAX_ATTEMPTS:raise
            problem=type(error).__name__
        delay=max(delay_from_server,min(45,3*2**(attempt-1))+random.uniform(0,1))
        # If the host requests a very long wait, stop rather than violate it.
        if delay>180:raise RuntimeError(f"{label}: server requests a long Retry-After ({delay:.0f}s). Resume later.")
        message=f"{label}: {problem}; retry {attempt+1}/{MAX_ATTEMPTS} in {delay:.1f}s"
        print(message,flush=True)
        if on_wait:on_wait(message)
        sleeper(delay)
    raise AssertionError("Unreachable retry state")

def fetch_archive(key,dest, *, opener=urllib.request.urlopen, sleeper=time.sleep):
    name,size,sha256=EXPECTED[key];base=BOARD_BASE if key in ("boards","opening") else BASE;dest=Path(dest).resolve();dest.parent.mkdir(parents=True,exist_ok=True)
    event(f"تنزيل {name} من GitHub")
    if dest.is_file():
        if dest.stat().st_size==size and digest(dest)==sha256:
            progress(size,size,"Verified local archive");return dest
        raise RuntimeError("Existing archive is corrupt; preserve it and choose a new path.")
    def load_manifest():
        with opener(base+"manifest.json",timeout=30) as r:return json.load(r)
    m=with_retry(load_manifest,"GitHub manifest",sleeper=sleeper)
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
            tmp=f.with_suffix(".part")
            def download_part():
                got=0
                with opener(base+expected,timeout=90) as r,tmp.open("wb") as o:
                    while b:=r.read(1024*1024):
                        got+=len(b)
                        if got>part["bytes"]:raise RuntimeError("GitHub sent oversized part")
                        o.write(b)
                        progress(done+got,size,f"Part {i+1}/{len(parts)} · {(done+got)/2**20:.1f}/{size/2**20:.1f} MiB")
                if got!=part["bytes"]:raise IncompleteDownload(f"Expected {part['bytes']} bytes, got {got}")
                if not valid_part(tmp,part):raise RuntimeError("GitHub part checksum mismatch")
                tmp.replace(f)
            with_retry(download_part,f"Part {i+1}/{len(parts)}",sleeper=sleeper,
                       on_wait=lambda msg:progress(done,size,msg))
            # Avoid opening connections in quick succession on shared runners.
            if i+1<len(parts):sleeper(1.0)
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
