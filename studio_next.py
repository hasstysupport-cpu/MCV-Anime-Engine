"""MCV Next: native GGUF image and motion pilots, separate processes and checkpoints."""
import argparse, hashlib, json, os, shutil, subprocess, sys, time, zipfile, tempfile, threading
from pathlib import Path
from PIL import Image, ImageOps, ImageStat
import design_studio as art
from film_pack import event, progress, sha
from film_pipeline import atomic_json
from cinema_openfield import image_ok, save_image
from board_pack import upload

REV = "mcv-next-1"
ENGINE = "0d314ccedb0f4c05f18da657f0955bdf84e03c80"
GIB = 2**30
MODELS = {
 "flux": ("moonbox-dev/FLUX.2-klein-4B-GGUF","3cab43a4ec4b97964c5d6d5f5bd15c005081bb58","flux-2-klein-4b-Q5_K_M.gguf",2772263488,"b1d66c914323652dd371d34c77769a4b99b725828bac5df0d67dfc48caf57d3a"),
 "qwen": ("unsloth/Qwen3-4B-GGUF","22c9fc8a8c7700b76a1789366280a6a5a1ad1120","Qwen3-4B-Q4_K_M.gguf",2497281312,"f6f851777709861056efcdad3af01da38b31223a3ba26e61a4f8bf3a2195813a"),
 "fluxvae": ("Comfy-Org/flux2-klein-4B","5b3abca5c0dc1ecd4eaf3340868d09063fc1c965","split_files/vae/flux2-vae.safetensors",336211292,"868fe7b343cc8f3a19dbcfcafbc3d5f888802be3f89bd81b65b3621a066ce8f3"),
 "wan4": ("QuantStack/Wan2.2-TI2V-5B-GGUF","57437632ddd08bdcbd1508c866aa22e126ed51d2","Wan2.2-TI2V-5B-Q4_K_M.gguf",3433116000,"95b19697b7f98e65b0a543640e9ca7b4dfec32e2a6e3731e8e10708be52655e2"),
 "wan5": ("QuantStack/Wan2.2-TI2V-5B-GGUF","57437632ddd08bdcbd1508c866aa22e126ed51d2","Wan2.2-TI2V-5B-Q5_K_M.gguf",3810603360,"4424633a876511b9be58a41119f7c9d762ea92b3cb74649cdb43cac850e42dba"),
 "t5": ("city96/umt5-xxl-encoder-gguf","b535255bee98c2b0a59ea7c0ae2dcd0c6657b3b7","umt5-xxl-encoder-Q4_K_M.gguf",3655145312,"17cf97a5bbbc60a646d6105b832b6f657ce904a8a1ad970e4b59df0c67584a40"),
 "wanvae": ("QuantStack/Wan2.2-TI2V-5B-GGUF","57437632ddd08bdcbd1508c866aa22e126ed51d2","VAE/Wan2.2_VAE.safetensors",1409400960,"e40321bd36b9709991dae2530eb4ac303dd168276980d3e9bc4b6e2b75fed156"),
}
GROUPS = {"design": ("flux","qwen","fluxvae"), "motion": ("wan4","wan5","t5","wanvae")}
STYLE = "High-end hand-drawn Japanese 2D anime production art, mature linework, fine dark outlines, precise anatomy, three-tone cel shading, muted cinematic colors. Not CGI. No text, no grids, no duplicate characters."
MOTION = "The young man takes a quiet breath, looks toward the door, then slowly turns his head and blinks once. Subtle cloth and hair movement. Locked camera, same drawn face, same clothing, no cuts, restrained 2D anime acting."
NEG = "3D CGI, photo, distorted anatomy, extra arms, malformed hands, morphing face, changing clothes, camera cuts, duplicate characters, captions, watermarks, flicker"

def base(work): return Path(work)/"studio_next"
# Reuse the layout and cast list only. Separate output/cache from the old generation engine.
def panel_path(work,id,key): return base(work)/"panels"/id/(key+".png")
def sheet(work,id):
    previous=art.root
    try:
        art.root=base
        return art.sheet(work,id)
    finally:
        art.root=previous
def models_dir(work): return Path(work)/"models_next"
def model_path(work,key): return models_dir(work)/key/Path(MODELS[key][2]).name
def digest(obj): return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def free_ram():
    v={line.split(":")[0]:int(line.split()[1])*1024 for line in Path("/proc/meminfo").read_text().splitlines() if line.startswith(("MemAvailable:","MemTotal:"))}
    avail=v["MemAvailable"]
    try:
        limit=Path("/sys/fs/cgroup/memory.max").read_text().strip()
        if limit!="max":
            avail=min(avail,max(0,int(limit)-int(Path("/sys/fs/cgroup/memory.current").read_text())))
    except (OSError,ValueError): pass
    return avail,v["MemTotal"]
def gpu_stats():
    raw=subprocess.check_output(["nvidia-smi","--query-gpu=name,memory.total,memory.free","--format=csv,noheader,nounits"],text=True).splitlines()[0]
    name,total,free=raw.rsplit(",",2)
    return name.strip(),int(total)*1024**2,int(free)*1024**2
def resources(work,check=True):
    ram,total=free_ram();name,vram,free=gpu_stats()
    disk=shutil.disk_usage(work).free
    result=dict(gpu=name,vram_gib=round(vram/GIB,2),vram_free_gib=round(free/GIB,2),ram_free_gib=round(ram/GIB,2),ram_total_gib=round(total/GIB,2),disk_free_gib=round(disk/GIB,2),cpu=os.cpu_count())
    print("MCV RESOURCES",json.dumps(result),flush=True)
    if check and (ram<5*GIB or free<10*GIB or disk<5*GIB): raise RuntimeError("Insufficient free memory/storage. Saved files preserved. Stop other jobs before retrying.")
    return result

def fetch_models(work,group):
    # Pinned public revisions and SHA256; only download required files, never repos of all weights.
    from huggingface_hub import hf_hub_download
    keys=GROUPS[group]
    cache=models_dir(work);cache.mkdir(parents=True,exist_ok=True)
    for i,key in enumerate(keys):
        repo,rev,file,size,expected=MODELS[key];p=model_path(work,key)
        if p.is_file() and p.stat().st_size==size and sha(p)==expected:
            progress(i+1,len(keys),key+" verified from disk");continue
        if shutil.disk_usage(cache).free<size+5*GIB:raise RuntimeError("Insufficient disk for "+key)
        event("تنزيل أوزان "+key)
        folder=cache/key/"download";folder.mkdir(parents=True,exist_ok=True)
        last=None
        for attempt in range(3):
            try:
                q=Path(hf_hub_download(repo_id=repo,revision=rev,filename=file,local_dir=folder))
                if q.stat().st_size!=size or sha(q)!=expected:raise RuntimeError("Model size or hash mismatch: "+key)
                p.parent.mkdir(parents=True,exist_ok=True);q.replace(p);last=None;break
            except Exception as e:
                last=e
                if attempt<2:time.sleep(5*(attempt+1))
        if last:raise last
        progress(i+1,len(keys),key+" verified")

def engine_flags():
    return ["--backend","all=cuda0,te=cpu","--params-backend","diffusion=cuda0,te=disk,vae=cpu","--mmap","--max-vram","11","--max-ram","5","--segmented-compute","on","--threads",str(min(os.cpu_count() or 1,2)),"--vae-tiling"]

def flux_args(cli,work,prompt,size,seed,out,refs=()):
    w,h=size
    return [str(cli),"--diffusion-model",str(model_path(work,"flux")),"--llm",str(model_path(work,"qwen")),"--vae",str(model_path(work,"fluxvae")),"-p",prompt,"-W",str(w),"-H",str(h),"--seed",str(seed),"--cfg-scale","1","--steps","4","--sampling-method","euler",*engine_flags(),*[a for p in refs for a in ("-r",str(p))],"-o",str(out)]

def motion_args(cli,work,key,prompt,ref,out,size=(576,320),frames=49,seed=42):
    w,h=size
    return [str(cli),"-M","vid_gen","--diffusion-model",str(model_path(work,key)),"--t5xxl",str(model_path(work,"t5")),"--vae",str(model_path(work,"wanvae")),"-p",prompt,"-n",NEG,"-i",str(ref),"-W",str(w),"-H",str(h),"--video-frames",str(frames),"--fps","16","--seed",str(seed),"--cfg-scale","6","--sampling-method","euler","--flow-shift","3","--steps","20",*engine_flags(),"-o",str(out)]

def launch(cmd,work):
    """New process for each generation; monitor actual RSS/free RAM and GPU usage."""
    before=resources(work);start=time.monotonic()
    peak_rss=peak_vram=0;min_ram=before["ram_free_gib"]
    p=subprocess.Popen(cmd)
    low=0;aborted=False
    try:
        while p.poll() is None:
            time.sleep(2)
            try:
                from psutil import Process
                pr=Process(p.pid);rss=sum(x.memory_info().rss for x in [pr,*pr.children(recursive=True)] if x.is_running())
                peak_rss=max(peak_rss,rss)
            except Exception:pass
            ram,_=free_ram();min_ram=min(min_ram,ram/GIB)
            try:
                _,total,free=gpu_stats();peak_vram=max(peak_vram,total-free)
            except Exception:pass
            low=low+1 if ram<768*1024**2 else 0
            if low>=3:
                aborted=True;p.terminate()
                try:p.wait(timeout=15)
                except subprocess.TimeoutExpired:p.kill()
                break
    finally:
        if p.poll() is None:p.kill()
        p.wait()
    metrics=dict(seconds=round(time.monotonic()-start,2),peak_process_rss_gib=round(peak_rss/GIB,2),peak_device_used_gib=round(peak_vram/GIB,2),min_available_ram_gib=round(min_ram,2),exit_code=p.returncode,ram_guard_stop=aborted)
    print("MCV MEASURED",json.dumps(metrics),flush=True)
    if p.returncode or aborted:raise RuntimeError("Generation stopped; checkpoints retained. "+json.dumps(metrics))
    return metrics

def reference(work,id):
    p=base(work)/"input"/(id+".png")
    return p if p.is_file() else art.source(work,id)

def panel_spec(work,id,key):
    desc=art.CAST[id][2]
    # One character and one actual angle per image, never a model-sheet collage.
    if key in art.VIEWS:
        action=art.VIEWS[key];size=(640,896)
    elif key in art.EXPRESSIONS:
        action="head and shoulders portrait, "+art.EXPRESSIONS[key]+", ivory background";size=(640,640)
    else:
        action="close-up anatomical hand study, "+art.HANDS[key[5:]]+", same skin tone and modest sleeve, ivory background";size=(640,640)
    ref=reference(work,id) if key=="front" else panel_path(work,id,"front")
    prompt=desc+". "+action+". Preserve the person's recognizable eyes, hair silhouette, skin tone and clothing; fully clothed. "+STYLE
    if key=="front":prompt=desc+". "+action+". Use the reference for facial identity only, follow the specified outfit and age. Fully clothed. "+STYLE
    seed=int(digest([id,key])[:8],16)%2**31
    sig=digest([REV,ENGINE,MODELS["flux"][4],MODELS["qwen"][4],MODELS["fluxvae"][4],prompt,size,seed,sha(ref)])
    return prompt,size,seed,ref,sig
def design(work,cli,ids):
    tasks=[(id,key) for id in ids for key in art.PANELS];total=len(tasks)
    for i,(id,key) in enumerate(tasks):
        prompt,size,seed,ref,sig=panel_spec(work,id,key)
        dest=panel_path(work,id,key);dest.parent.mkdir(parents=True,exist_ok=True)
        if not image_ok(dest,sig,*size):
            event("تصميم "+id+" / "+key)
            with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
                out=Path(scratch)/"image.png"
                measured=launch(flux_args(cli,work,prompt,size,seed,out,[ref]),work)
                with Image.open(out) as im:
                    if im.size!=size:raise RuntimeError("Wrong image dimensions")
                    if max(ImageStat.Stat(im.convert("RGB")).stddev)<2:raise RuntimeError("Blank generated image")
                    save_image(im.convert("RGB"),dest,sig,dict(id=id,panel=key,prompt=prompt,approval="UNREVIEWED",metrics=measured))
        if key==art.PANELS[-1]:
            sheet(work,id)
            # A verified portable per-character checkpoint can be downloaded before the full cast finishes.
            archive_design(work,[id])
        progress(i+1,total,id+"/"+key)
    return archive_design(work,ids)
def archive_design(work,ids):
    root=base(work);files=[]
    for id in ids:
        for key in art.PANELS:
            _,size,_,_,sig=panel_spec(work,id,key);p=panel_path(work,id,key)
            if not image_ok(p,sig,*size):raise RuntimeError("Unverified "+str(p))
            files.extend([p,p.with_suffix(".json")])
        files.append(sheet(work,id))
    archive=root/("MCV_Next_Design_"+("all" if set(ids)==set(art.CAST) else "_".join(ids))+".zip")
    manifest={"approval":"UNREVIEWED","engine":ENGINE,"cast":ids,"files":{str(p.relative_to(root)):sha(p) for p in files}}
    tmp=archive.with_suffix(".tmp.zip")
    with zipfile.ZipFile(tmp,"w",zipfile.ZIP_STORED) as z:
        z.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False))
        for p in files:z.write(p,p.relative_to(root))
    with zipfile.ZipFile(tmp) as z:
        if z.testzip() is not None:raise RuntimeError("Corrupt ZIP")
    tmp.replace(archive);return archive

def probe_video(path,frames,size):
    s=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-select_streams","v:0","-show_streams","-of","json",str(path)],text=True))["streams"][0]
    if int(s["nb_read_frames"])!=frames or (s["width"],s["height"])!=size:raise RuntimeError("Incomplete frame count or resolution")
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(path),"-f","null","-"],check=True)
    return dict(frames=frames,width=size[0],height=size[1],fps=s["avg_frame_rate"],duration=s.get("duration"))

def compare(work,cli,shot,prompt=MOTION,frames=49):
    if frames<9 or (frames-1)%4 or frames>81:raise ValueError("Choose 9–81 frames, 4n+1")
    root=base(work)/"motion";root.mkdir(parents=True,exist_ok=True)
    size=(576,320)
    with Image.open(shot) as im:
        if im.width/im.height<1.3:raise ValueError("Use a landscape shot, not a character sheet or portrait.")
        fitted=ImageOps.fit(im.convert("RGB"),size,Image.Resampling.LANCZOS)
    ref=root/"input.png";fitted.save(ref)
    report={}
    for i,key in enumerate(("wan4","wan5")):
        out=root/(key+".mp4");meta=out.with_suffix(".json")
        sig=digest([REV,ENGINE,MODELS[key][4],MODELS["t5"][4],MODELS["wanvae"][4],sha(ref),prompt,size,frames,42])
        if out.exists() and meta.exists():
            try:
                got=json.loads(meta.read_text())
                if got["signature"]==sig and got["sha256"]==sha(out):
                    probe_video(out,frames,size);report[key]=got;progress(i+1,2,key+" cached");continue
            except Exception:pass
        event("تحريك "+key+" — نفس الصورة ونفس seed")
        with tempfile.TemporaryDirectory(dir=root) as scratch:
            scratch=Path(scratch);pattern=scratch/"frame_%05d.png"
            metrics=launch(motion_args(cli,work,key,prompt,ref,pattern,size,frames),work)
            imgs=sorted(scratch.glob("frame_*.png"))
            if len(imgs)!=frames:raise RuntimeError("Engine produced "+str(len(imgs))+" frames; expected "+str(frames))
            for n,p in enumerate(imgs):
                with Image.open(p) as im:
                    if im.size!=size:raise RuntimeError("Wrong frame size")
                    if n in (0,frames//2,frames-1) and max(ImageStat.Stat(im.convert("RGB")).stddev)<2:raise RuntimeError("Blank video frame")
                with Image.open(p) as check:check.verify()
            # image2 consumes a numbered, contiguous sequence.
            first=int(imgs[0].stem.split("_")[-1]);expected=[scratch/f"frame_{n:05d}.png" for n in range(first,first+frames)]
            if imgs!=expected:raise RuntimeError("Noncontiguous frames")
            tmp=scratch/"output.mp4"
            subprocess.run(["ffmpeg","-y","-v","error","-framerate","16","-start_number",str(first),"-i",str(pattern),"-c:v","libx264","-pix_fmt","yuv420p","-crf","17","-threads","2","-movflags","+faststart",str(tmp)],check=True)
            details=probe_video(tmp,frames,size);tmp.replace(out)
            row=dict(signature=sig,sha256=sha(out),metrics=metrics,video=details,approval="UNREVIEWED")
            atomic_json(meta,row);report[key]=row
        progress(i+1,2,key+" encoded and checked")
    atomic_json(root/"comparison.json",report)
    archive=root/"MCV_Next_Wan_Comparison.zip";temp=archive.with_suffix(".tmp.zip")
    with zipfile.ZipFile(temp,"w",zipfile.ZIP_STORED) as z:
        for name in ("input.png","wan4.mp4","wan5.mp4","wan4.json","wan5.json","comparison.json"):z.write(root/name,name)
    with zipfile.ZipFile(temp) as z:
        if z.testzip() is not None:raise RuntimeError("Corrupt comparison archive")
    temp.replace(archive)
    return report

def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=["resources","fetch","design","compare","shot","upload"])
    p.add_argument("--work",required=True);p.add_argument("--cli");p.add_argument("--group",choices=GROUPS);p.add_argument("--cast",default="all");p.add_argument("--image");p.add_argument("--prompt",default=MOTION);p.add_argument("--frames",type=int,default=49);p.add_argument("--archive")
    a=p.parse_args();work=Path(a.work);work.mkdir(parents=True,exist_ok=True)
    if a.action=="resources":resources(work)
    elif a.action=="fetch":fetch_models(work,a.group)
    elif a.action=="design":print("ARCHIVE",design(work,a.cli,art.select(a.cast)),flush=True)
    elif a.action=="compare":print(json.dumps(compare(work,a.cli,a.image,a.prompt,a.frames),indent=2))
    elif a.action=="shot":
        # Original visual benchmark independent of the dialogue adaptation.
        ref=reference(work,"HERO");out=base(work)/"pilot.png";out.parent.mkdir(parents=True,exist_ok=True)
        prompt="Single cinematic widescreen shot in a modest old plaster room at night, young Saudi Arab man in white thobe and sandals, medium shot from waist up, looking toward a wooden doorway, tense and thoughtful, amber lamp and blue shadows. Preserve face from reference; no text. "+STYLE
        sig=digest([REV,ENGINE,MODELS["flux"][4],sha(ref),prompt])
        if not image_ok(out,sig,896,512):
            with tempfile.TemporaryDirectory(dir=out.parent) as d:
                temp=Path(d)/"image.png";metrics=launch(flux_args(a.cli,work,prompt,(896,512),42,temp,[ref]),work)
                with Image.open(temp) as im:
                    if im.size!=(896,512) or max(ImageStat.Stat(im.convert("RGB")).stddev)<2:raise RuntimeError("Invalid shot")
                    save_image(im.convert("RGB"),out,sig,dict(approval="UNREVIEWED",metrics=metrics))
        print("PILOT",out,flush=True)
    elif a.action=="upload":print(upload(a.archive))
if __name__=="__main__":main()
