"""Fetch the original signed-by-hash project and load private aligned audio."""
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

PROJECT_SHA="fc5d4db15e50c851a05ca711fc85cbfe24c286b34ebf1c20362fe489e25c5f24"
PROJECT_SIZE=181964296
PROJECT_ID="1QrnDOYo1dqgJLE3RqLtqjq6ssnIGOh9R"
AUDIO_SHA="bf23c5600dbda7427469db54e53258058eef9433f52b5e8947126813980a4791"

def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

def event(stage):print("MCV_STATUS "+stage,flush=True)
def progress(done,total,detail):
    print("MCV_PROGRESS "+json.dumps(dict(done=done,total=total,detail=detail),ensure_ascii=False),flush=True)

def extract(archive, target, expected):
    target=Path(target)
    if sha(archive)!=expected:raise RuntimeError("Archive SHA256 mismatch.")
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise RuntimeError("Archive CRC error.")
        for f in z.infolist():
            p=(target/f.filename).resolve()
            if target.resolve() not in p.parents:raise RuntimeError("Unsafe archive member.")
        temp=Path(tempfile.mkdtemp(prefix=target.name+"-extract-",dir=target.parent))
        try:
            total=len(z.infolist())
            for n,f in enumerate(z.infolist(),1):
                z.extract(f,temp)
                if n==total or n%8==0:progress(n,total,f"{n}/{total} archive entries")
            if target.exists():raise FileExistsError(target)
            temp.rename(target)
        finally:
            if temp.exists():shutil.rmtree(temp)

def verify_inputs(root):
    rows=json.loads((root/"manifest.json").read_text())["files"]
    for i,row in enumerate(rows,1):
        p=root/row["path"]
        if not p.is_file() or p.stat().st_size!=row["bytes"] or sha(p)!=row["sha256"]:
            raise RuntimeError("Input damaged: "+row["path"])
        if i%10==0 or i==len(rows):progress(i,len(rows),f"{i}/{len(rows)} verified")

def prepare(work, audio):
    work=Path(work).resolve();work.mkdir(parents=True,exist_ok=True)
    project=work/"source"; voice=work/"audio"; archive=work/"source.zip"
    event("التحقق من حزمة الصور واللقطات الأصلية")
    if not project.exists():
        if not archive.exists():
            partial=archive.with_suffix(".zip.part")
            subprocess.run([sys.executable,"-m","gdown",PROJECT_ID,"-O",str(partial)],check=True)
            if partial.stat().st_size!=PROJECT_SIZE or sha(partial)!=PROJECT_SHA:
                raise RuntimeError("Original project download checksum mismatch.")
            partial.rename(archive)
        event("فك حزمة الفيلم الأصلية")
        extract(archive,project,PROJECT_SHA)
    event("فحص بصمات الصور واللقطات")
    verify_inputs(project)
    event("التحقق من الصوت الجديد")
    if sha(audio)!=AUDIO_SHA:raise RuntimeError("Choose MCV_Khof_EP01_Aligned_Audio.zip, not the old recording.")
    if not voice.exists():extract(audio,voice,AUDIO_SHA)
    # Recheck the extracted contents against the archive, not just its name.
    with zipfile.ZipFile(audio) as z:
        for f in z.infolist():
            data=z.read(f)
            if hashlib.sha256(data).hexdigest()!=sha(voice/f.filename):raise RuntimeError("Aligned audio damaged.")
    timeline=json.loads((voice/"timeline.json").read_text())
    assert timeline["line_count"]==244 and timeline["total_frames"]==33089
    print("Verified: original assets, 12 scenes, 244 lines; 22:58.7 new audio.",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--work",required=True);p.add_argument("--audio",required=True);a=p.parse_args();prepare(a.work,a.audio)
