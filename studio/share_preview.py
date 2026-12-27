"""Create a phone-friendly burned-caption share copy of a verified master."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from studio import project as p
from tools import shotpack

def media_info(path):
    return json.loads(subprocess.check_output([
        "ffprobe","-v","error","-show_entries","stream=codec_type,codec_name:format=duration",
        "-of","json",str(path)]))

def burn(root,config):
    p.require_approval(root,config,"boards")
    pack,sha=p.verified_manifest(root,config)
    master=root/"exports"/"final.mp4"
    record=p.read(root/"exports"/"export.json")
    if record!={"signature":p.export_signature(root,config,pack,sha),"sha256":shotpack.digest(master)}:
        raise ValueError("Master is missing or stale. Assemble the current reviewed project first.")
    post=config.get("post",{})
    if not post.get("captions"):
        raise ValueError("Add an aligned SRT caption file before creating a burned-caption share preview.")
    caption=p.asset_path(root,post["captions"])
    if caption.suffix.lower()!=".srt":raise ValueError("Use UTF-8 SRT captions")
    # Only a fixed, simple filename enters the filter graph. Never interpolate project paths.
    out=root/"exports"/"share.mp4"
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage=Path(tmp)
        shutil.copyfile(caption,stage/"captions.srt")
        result=stage/"share.mp4"
        cmd=["ffmpeg","-hide_banner","-v","error","-nostdin","-y","-i",str(master.resolve()),
             "-map","0:v:0","-map","0:a:0?" ,
             "-vf","subtitles=captions.srt:force_style='FontName=DejaVu Sans,FontSize=20,Bold=-1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=0,Alignment=2,MarginV=25'",
             "-c:v","libx264","-crf","20","-preset","medium","-pix_fmt","yuv420p","-c:a","copy","-movflags","+faststart",str(result)]
        (stage/'font-cache').mkdir()
        subprocess.run(cmd,cwd=stage,env={**os.environ,'XDG_CACHE_HOME':str(stage/'font-cache')},check=True)
        if shotpack.probe(result)!=(pack["frames"],24,1280,720):
            raise ValueError("Burned-caption copy changed the verified video frame count.")
        original=media_info(master);copy=media_info(result)
        def streams(info):return [s["codec_type"] for s in info["streams"]]
        if streams(copy)!=[t for t in streams(original) if t in ("video","audio")]:
            raise ValueError("Burned-caption copy changed expected video/audio streams.")
        if abs(float(copy["format"]["duration"])-float(original["format"]["duration"]))>1/24+0.005:
            raise ValueError("Phone preview duration differs from the verified master.")
        result.replace(out)
    shotpack.atomic_json(out.with_suffix(".json"),{"master_sha256":shotpack.digest(master),"captions_sha256":shotpack.digest(caption),"share_sha256":shotpack.digest(out)})
    print("Verified burned-caption share preview:",out,flush=True)
    return out
