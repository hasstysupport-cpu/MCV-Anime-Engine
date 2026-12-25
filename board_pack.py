"""Portable, validated board-only handoff between authorized GPU runtimes."""
import argparse, hashlib, json, os, shutil, subprocess, tempfile, zipfile
from pathlib import Path
from film_pipeline import verify_plan, import_renderer, board_jobs, board_path, quarantine
from film_pack import sha, event, progress

NAME="MCV_Khof_EP01_Boards.zip"
MAX_BYTES=3*1024**3

def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()

def describe(work,scene=None):
    work=Path(work).resolve()
    scenes,_=verify_plan(work)
    if scene:
        scenes=[s for s in scenes if s["id"]==scene]
        if not scenes:raise ValueError("Unknown scene: "+scene)
    out=work/"progress_dialogue";out.mkdir(exist_ok=True)
    r,_=import_renderer(work/"source",out)
    files={}
    for name in board_jobs(r,scenes):
        for suffix in (".png",".json"):
            files["boards/"+name+suffix]=r.BOARD/(name+suffix)
    # Include the already available original stills; raw video stays in the
    # existing GitHub source pack and needs no second upload.
    for s in scenes:
        for x in s["shots"]:
            src=x.get("source_board")
            if not x.get("raw") and src and not src.startswith("F"):
                p=board_path(r,x)
                files["reference_boards/"+p.name]=p
    return scenes,files

def validate_png(path):
    from PIL import Image
    with Image.open(path) as im:
        if im.format!="PNG" or min(im.size)<32:raise RuntimeError("Invalid board image")
        im.verify()

def validate_generated(root,names):
    for name in names:
        if name.startswith("boards/") and name.endswith(".png"):
            p=root/name
            validate_png(p)
            record=json.loads(p.with_suffix(".json").read_text())
            if record.get("sha256")!=sha(p):raise RuntimeError("Board metadata mismatch: "+name)

def create(work,dest,scene=None):
    scenes,files=describe(work,scene)
    event("فحص الكادرات المحفوظة وتجهيز الحزمة")
    dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix(".part")
    entries=[]
    for i,(name,p) in enumerate(sorted(files.items()),1):
        if not p.is_file():raise RuntimeError("Missing board file: "+name)
        if name.endswith(".png"):
            validate_png(p)
            if name.startswith("boards/") and json.loads(p.with_suffix(".json").read_text()).get("sha256")!=sha(p):
                raise RuntimeError("Board checksum mismatch: "+name)
        entries.append(dict(path=name,size=p.stat().st_size,sha256=sha(p)))
        progress(i,len(files),f"{i}/{len(files)} verified")
    if sum(x["size"] for x in entries)>MAX_BYTES:raise RuntimeError("Board pack is too large")
    manifest=dict(format="MCV-boards-v1",plan_sha256=hashlib.sha256(canonical(scenes)).hexdigest(),files=entries)
    with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_STORED,allowZip64=True) as z:
        z.writestr("manifest.json",canonical(manifest))
        for i,row in enumerate(entries,1):
            z.write(files[row["path"]],row["path"])
            progress(i,len(entries),f"{i}/{len(entries)} packed")
    with zipfile.ZipFile(tmp) as z:
        if z.testzip() is not None:raise RuntimeError("ZIP CRC validation failed")
    tmp.replace(dest)
    print("VERIFIED BOARD PACK",dest,"bytes",dest.stat().st_size,"SHA256",sha(dest),flush=True)
    return dest

def restore(work,archive,scene=None):
    scenes,files=describe(work,scene)
    archive=Path(archive)
    event("فحص حزمة الكادرات قبل التحريك")
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or set(names)!=set(files)|{"manifest.json"}:
            raise RuntimeError("Unexpected, duplicate, missing or unsafe archive members")
        if sum(x.file_size for x in z.infolist())>MAX_BYTES or z.getinfo("manifest.json").file_size>4*1024**2:
            raise RuntimeError("Board archive exceeds size limit")
        m=json.loads(z.read("manifest.json"))
        if m.get("format")!="MCV-boards-v1" or m.get("plan_sha256")!=hashlib.sha256(canonical(scenes)).hexdigest():
            raise RuntimeError("Board pack does not match this episode's timeline")
        rows=m["files"]
        if len(rows)!=len(files) or {x["path"] for x in rows}!=set(files):
            raise RuntimeError("Board manifest mismatch")
        with tempfile.TemporaryDirectory(prefix="mcv-board-check-",dir=Path(work)) as td:
            root=Path(td)
            for i,row in enumerate(rows,1):
                name=row["path"];p=root/name
                if z.getinfo(name).file_size!=row["size"]:raise RuntimeError("Size mismatch: "+name)
                p.parent.mkdir(parents=True,exist_ok=True)
                with z.open(name) as src,p.open("wb") as dst:shutil.copyfileobj(src,dst,1024*1024)
                if sha(p)!=row["sha256"]:raise RuntimeError("SHA256 mismatch: "+name)
                if name.startswith("reference_boards/") and sha(files[name])!=row["sha256"]:
                    raise RuntimeError("Original reference mismatch: "+name)
                progress(i,len(rows),f"{i}/{len(rows)} checked")
            validate_generated(root,files)
            # Nothing is installed until the entire package is verified.
            for row in rows:
                name=row["path"]
                if not name.startswith("boards/"):continue
                dest=files[name]
                if dest.is_file() and sha(dest)==row["sha256"]:continue
                quarantine(Path(work)/"progress_dialogue",dest)
                tmp=dest.with_suffix(dest.suffix+".import")
                shutil.copyfile(root/name,tmp);tmp.replace(dest)
    print("VERIFIED BOARD IMPORT",len(files),"files; no image generation required",flush=True)

def upload(archive,receipt=None,force=False):
    """Official anonymous multipart upload; never print the returned guest token."""
    archive=Path(archive).resolve()
    if not archive.is_file():raise FileNotFoundError(archive)
    digest=sha(archive)
    receipt=Path(receipt or archive.with_suffix(".gofile.json"))
    if receipt.is_file() and not force:
        data=json.loads(receipt.read_text())
        if data.get("sha256")==digest and data.get("downloadPage","").startswith("https://gofile.io/d/"):
            print("Previous GoFile upload link (expiration not checked):",data["downloadPage"],flush=True)
            return data["downloadPage"]
    event("رفع ZIP الكادرات إلى GoFile")
    # curl streams the file and provides a real transfer progress bar.
    # Use exactly one upload per invocation, no blind retries/duplicate posts.
    with tempfile.TemporaryDirectory() as d:
        response=Path(d)/"response.json"
        subprocess.run(["curl","--fail-with-body","--show-error","--progress-bar",
                        "--connect-timeout","30","--max-time","3600","-o",str(response),
                        "-F","file=@"+str(archive)+";type=application/zip",
                        "https://upload.gofile.io/uploadfile"],check=True)
        obj=json.loads(response.read_text())
        if obj.get("status")!="ok":raise RuntimeError("GoFile upload failed: "+str(obj.get("status","unknown")))
        data=obj["data"]
        link=data.get("downloadPage","")
        if not link.startswith("https://gofile.io/d/") or int(data.get("size",-1))!=archive.stat().st_size:
            raise RuntimeError("GoFile response did not confirm link and size")
        md5=hashlib.md5()
        with archive.open("rb") as f:
            for b in iter(lambda:f.read(1024*1024),b""):md5.update(b)
        if data.get("md5") and data["md5"].lower()!=md5.hexdigest():
            raise RuntimeError("GoFile upload checksum mismatch")
        result=dict(downloadPage=link,sha256=digest,size=archive.stat().st_size)
        tmp=receipt.with_suffix(".tmp");tmp.write_text(json.dumps(result));tmp.replace(receipt)
    print("GOFILE:",link,flush=True)
    return link

def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["create","restore","upload"]);p.add_argument("--work");p.add_argument("--archive",required=True);p.add_argument("--force",action="store_true");p.add_argument("--scene")
    a=p.parse_args()
    if a.action=="upload":upload(a.archive,force=a.force)
    elif not a.work:p.error("--work is required")
    elif a.action=="create":create(a.work,a.archive,a.scene)
    else:restore(a.work,a.archive,a.scene)
if __name__=="__main__":main()
