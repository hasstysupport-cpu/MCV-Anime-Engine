"""GPU-only animation with existing MCV artwork; CPU-only verified preflight."""
import argparse, gc, hashlib, json, math, os, shutil, subprocess, sys, threading, time
from pathlib import Path
from film_timeline import plan
from film_pack import event, progress, sha

ANIMAGINE="cagliostrolab/animagine-xl-4.0"
ANIMAGINE_REV="2b7c1b397761bf5bd3cc42e5b39ec99314a75a96"

def atomic_json(p,data):
    p=Path(p);temp=p.with_suffix(".tmp.json");temp.write_text(json.dumps(data,ensure_ascii=False,indent=2));temp.replace(p)

def ff(*args):
    subprocess.run(["ffmpeg","-y","-v","error",*map(str,args)],check=True)

def frames(path):
    t=subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=nb_frames,width,height,r_frame_rate","-of","json",str(path)],text=True)
    s=json.loads(t)["streams"][0];return int(s["nb_frames"]),int(s["width"]),int(s["height"]),s["r_frame_rate"]

def valid_clip(path, n):
    try:return frames(path)==(n,576,320,"24/1")
    except Exception:return False

def verify_plan(work):
    source=work/"source";audio=work/"audio";p=plan(source,audio)
    t=json.loads((audio/"timeline.json").read_text())
    assert sum(s["frames"] for s in p)==t["total_frames"]==33089
    for s in p:
        for x in s["shots"]:
            assert 1<=x["frames"]<=240 and x["render_frames"]%8==1 and x["render_frames"]<=241
            if x.get("raw"):
                info=frames(source/"inputs"/x["raw"])
                if info[0]<x["frames"] or info[1:]!=(576,320,"24/1"):raise RuntimeError("Raw shot too short: "+x["id"])
            if x.get("reference") and not (source/"inputs/EP01_Assets"/x["reference"]).is_file():raise RuntimeError("Missing reference.")
    return p,t

def import_renderer(source, output):
    sys.path.insert(0,str(source))
    import resume_s03 as base
    import render_episode as r
    # Original project is immutable. Dialogue timeline has a separate cache;
    # never reuse old subtitle/audio-bearing cuts.
    base.OUT=output;r.OUT=output
    r.BOARD=output/"boards";r.CLIP=output/"clips";r.CUT=output/"cuts"
    for p in (r.BOARD,r.CLIP,r.CUT):p.mkdir(parents=True,exist_ok=True)
    return r,base

def board_jobs(r, scenes):
    from collections import OrderedDict
    jobs=OrderedDict()
    for s in scenes:
        for x in s["shots"]:
            if x.get("raw"):continue
            src=x.get("source_board")
            if src:
                if src.startswith("F"):
                    match=next(v for v in r.FIXES if v[0]==src)
                    jobs[src]=(match[2],r.NEG+", "+match[3],None)
                continue
            jobs[x["board_id"]]=(x["image_prompt"],r.NEG,x.get("reference"))
    return jobs

def board_path(r,x):
    src=x.get("source_board")
    if src:return (r.BOARD if src.startswith("F") else r.IN/"S03_Keyframes")/(src+".png")
    return r.BOARD/(x["board_id"]+".png")

def quarantine(root, *paths):
    """Preserve partial/corrupt checkpoints without making the whole film unrecoverable."""
    present=[Path(p) for p in paths if Path(p).exists()]
    if not present:return
    directory=Path(root)/"recovery"/str(time.time_ns())
    directory.mkdir(parents=True,exist_ok=False)
    for p in present:
        p.replace(directory/p.name)
    print("Preserved incomplete checkpoint:",directory.name,flush=True)

def ensure_boards(r,base,scenes):
    from PIL import Image,ImageOps,ImageDraw
    jobs=board_jobs(r,scenes);todos=[]
    for name,(prompt,neg,ref) in jobs.items():
        dst=r.BOARD/(name+".png");meta=dst.with_suffix(".json")
        valid=False
        if dst.exists() and meta.exists():
            try:
                with Image.open(dst) as im:im.verify()
                valid=json.loads(meta.read_text()).get("sha256")==sha(dst)
            except (OSError,ValueError,KeyError):valid=False
        if not valid:
            quarantine(r.OUT,dst,meta)
            todos.append((name,prompt,neg,ref))
    event("تصميم كادرات الفيلم من المراجع المعتمدة")
    progress(len(jobs)-len(todos),len(jobs),f"{len(jobs)-len(todos)}/{len(jobs)} saved boards")
    if todos:
        import torch
        from huggingface_hub import snapshot_download
        from diffusers import StableDiffusionXLPipeline,StableDiffusionXLImg2ImgPipeline,EulerAncestralDiscreteScheduler
        event("تنزيل أوزان Animagine XL 4.0")
        model=snapshot_download(ANIMAGINE,revision=ANIMAGINE_REV,allow_patterns=["model_index.json","scheduler/*","text_encoder/*","text_encoder_2/*","tokenizer/*","tokenizer_2/*","unet/*","vae/*"],max_workers=2)
        # Keep text-to-image and reference-conditioned pipelines separate.
        # Sharing components after installing Accelerate offload hooks can leave
        # stale hooks on the other pipeline, especially on T4.
        finished=len(jobs)-len(todos)
        for reference_mode in (False,True):
            group=[job for job in todos if bool(job[3])==reference_mode]
            if not group:continue
            event("تحميل نموذج الرسم بالمراجع" if reference_mode else "تحميل نموذج الرسم من الوصف")
            cls=StableDiffusionXLImg2ImgPipeline if reference_mode else StableDiffusionXLPipeline
            pipe=cls.from_pretrained(model,torch_dtype=torch.float16,use_safetensors=True,add_watermarker=False)
            pipe.scheduler=EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)
            pipe.enable_model_cpu_offload();pipe.vae.enable_slicing()
            try:
                for name,prompt,neg,ref in group:
                    event("رسم "+name)
                    seed=int(hashlib.sha256(name.encode()).hexdigest()[:8],16)
                    params=dict(prompt=prompt+", "+r.STYLE+", expressive natural acting, cinematic depth, consistent clothing and proportions",negative_prompt=neg+", flat vector shapes, inconsistent face, malformed anatomy",num_inference_steps=28,guidance_scale=5,generator=torch.Generator("cpu").manual_seed(seed))
                    def step(p,idx,t,kwargs):
                        print(f"Image diffusion step {idx+1}",flush=True);return kwargs
                    params["callback_on_step_end"]=step
                    with torch.inference_mode():
                        if ref:
                            with Image.open(r.IN/"EP01_Assets"/ref) as anchor:
                                ref_image=ImageOps.fit(anchor.convert("RGB"),(1344,768),method=Image.Resampling.LANCZOS)
                            out=pipe(**params,image=ref_image,strength=.70).images[0]
                        else:out=pipe(**params,width=1344,height=768).images[0]
                    dst=r.BOARD/(name+".png");temp=dst.with_suffix(".tmp.png");out.save(temp)
                    with Image.open(temp) as im:im.verify()
                    temp.replace(dst);meta=dst.with_suffix(".json")
                    atomic_json(meta,{"id":name,"seed":seed,"reference":ref,"sha256":sha(dst),"visual_status":"unreviewed"})
                    base.copy_checkpoint(dst);base.copy_checkpoint(meta)
                    finished+=1
                    progress(finished,len(jobs),f"{finished}/{len(jobs)} boards | {name}")
            finally:
                del pipe;gc.collect();torch.cuda.empty_cache()
    # Save scene review sheets to make continuity checking possible.
    event("لوحات مراجعة الوجوه والكادرات")
    for s in scenes:
        pictures=[]
        for x in s["shots"]:
            if x.get("raw"):continue
            p=board_path(r,x)
            if p.is_file() and p not in pictures:pictures.append(p)
        if not pictures:continue
        sheet=Image.new("RGB",(960,math.ceil(len(pictures)/3)*200),(14,19,30));d=ImageDraw.Draw(sheet)
        for i,p in enumerate(pictures):
            xx=(i%3)*320;yy=(i//3)*200
            with Image.open(p) as im:sheet.paste(ImageOps.fit(im.convert("RGB"),(316,176)),(xx+2,yy))
            d.text((xx+4,yy+178),p.stem[:42],fill="white")
        dest=r.OUT/(s["id"]+"_boards.jpg");sheet.save(dest,quality=92);base.copy_checkpoint(dest)

def trim_silent(src,dst,n):
    ff("-i",src,"-map","0:v:0","-an","-frames:v",n,"-c:v","libx264","-threads","2","-crf","18","-pix_fmt","yuv420p","-r","24",dst)
    if not valid_clip(dst,n):raise RuntimeError("Trim verification failed: "+str(dst))

def concat_video(files,target,total):
    lst=target.with_suffix(".txt");lst.write_text("\n".join("file '"+str(p.resolve())+"'" for p in files)+"\n")
    tmp=target.with_suffix(".tmp.mp4")
    ff("-f","concat","-safe","0","-i",lst,"-c","copy",tmp)
    if not valid_clip(tmp,total):raise RuntimeError("Video concatenation mismatch")
    tmp.replace(target)

def compose(work,video,output,total,preview=False):
    # Entire master is muxed once; no old narration, no baked old captions,
    # and no estimated global time stretch.
    audio=work/"audio"
    tmp=output.with_suffix(".tmp.mp4")
    style="FontName=Noto Sans Arabic,FontSize=25,PrimaryColour=&H00FFFFFF,OutlineColour=&H00111111,Outline=2,BorderStyle=1,Alignment=2,MarginV=14"
    args=["-i",video,"-i",audio/"master.flac"]
    # Use only the supplied CC0 television effects, placed entirely in the
    # one-second transition before S03, never over the first dialogue.
    fx=work/"source/inputs/S03_Audio/audio_prep"
    static=fx/"tv_static_CC0_preview.mp3";cut=fx/"tv_switch_off_CC0_preview.mp3"
    if not preview and static.is_file() and cut.is_file():
        scene3=next(x for x in json.loads((audio/"timeline.json").read_text())["scenes"] if x["id"]=="S03")
        start=round(scene3["start_sample"]/24)
        filt=(f"[2:a]atrim=duration=0.65,afade=t=out:st=0.50:d=0.15,volume=0.10,adelay={start-900}:all=1[s];"
              f"[3:a]atrim=duration=0.16,volume=0.12,adelay={start-220}:all=1[c];"
              "[1:a][s][c]amix=inputs=3:duration=first:normalize=0[a]")
        args+=["-i",static,"-i",cut,"-filter_complex",filt,"-map","[a]"]
    else:args+=["-map","1:a:0"]
    ff(*args,"-map","0:v:0",
       "-vf",f"subtitles={audio/'captions.srt'}:force_style='{style}'","-frames:v",total,
       "-c:v","libx264","-threads","2","-crf","17","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-t",total/24,"-movflags","+faststart",tmp)
    if not valid_clip(tmp,total):raise RuntimeError("Final frame count mismatch")
    audio_stream=subprocess.check_output(["ffprobe","-v","error","-select_streams","a:0","-show_entries","stream=codec_type","-of","csv=p=0",str(tmp)],text=True).strip()
    if audio_stream!="audio":raise RuntimeError("Final audio stream missing")
    duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(tmp)]))
    if abs(duration-total/24)>.12:raise RuntimeError("Final duration mismatch")
    tmp.replace(output)

def memory_report(label):
    """Report real available host RAM, not total RAM or a guessed ETA."""
    try:
        mem=dict(line.split(":",1) for line in Path("/proc/meminfo").read_text().splitlines())
        available=int(mem["MemAvailable"].split()[0])/1024**2
        total=int(mem["MemTotal"].split()[0])/1024**2
        print(f"RAM {label}: {available:.2f} / {total:.2f} GiB available",flush=True)
    except (OSError,KeyError,ValueError):pass

def run_phase(work,mode,phase):
    # Never import torch or diffusers in the supervisor. When the board
    # process exits, the OS releases its CPU allocation AND CUDA context.
    # Avoid Xet's parallel transfer buffers on small Colab runtimes.
    env=dict(os.environ,HF_HUB_DISABLE_XET="1",HF_HUB_ENABLE_HF_TRANSFER="0")
    memory_report("before "+phase)
    cmd=[sys.executable,"-u",str(Path(__file__).resolve()),"--work",str(work),"--mode",mode,"--phase",phase]
    result=subprocess.run(cmd,env=env)
    memory_report("after "+phase)
    if result.returncode:
        if result.returncode==-9:
            print(f"MCV_STATUS المرحلة {phase} توقفت بإشارة SIGKILL؛ قد تكون الذاكرة غير كافية. اللقطات المحفوظة لم تُحذف.",flush=True)
        raise subprocess.CalledProcessError(result.returncode,cmd)

def main():
    p=argparse.ArgumentParser();p.add_argument("--work",required=True);p.add_argument("--mode",choices=["verify","boards","preview","opening","episode"],default="episode");p.add_argument("--phase",choices=["all","boards","motion"],default="all");a=p.parse_args()
    work=Path(a.work).resolve();scenes,t=verify_plan(work)
    print("PLAN VERIFIED",len(scenes),"scenes",sum(len(s["shots"]) for s in scenes),"shots",t["total_frames"],"frames",flush=True)
    if a.mode=="verify":return
    if a.phase=="all":
        event("المرحلة 1: الرسم والتحقق من الصور المحفوظة")
        run_phase(work,a.mode,"boards")
        if a.mode=="boards":return
        event("المرحلة 2: التحريك بعد خروج نموذج الرسم وتحرير الذاكرة")
        run_phase(work,a.mode,"motion")
        return
    out=work/"progress_dialogue";out.mkdir(exist_ok=True);r,base=import_renderer(work/"source",out)
    r.restore_progress()
    if a.mode=="preview":scenes=[dict(scenes[0],shots=scenes[0]["shots"][:1])]
    elif a.mode=="opening":scenes=scenes[:1]
    atomic_json(out/"shot_plan.json",scenes);base.copy_checkpoint(out/"shot_plan.json")
    if a.phase=="boards":
        base.require_gpu()
        ensure_boards(r,base,scenes)
        return
    # No torch import in the motion controller. ComfyUI owns its GPU/RAM
    # allocations; all board checkpoints were verified by the board worker.
    if a.mode=="boards":raise RuntimeError("Invalid motion phase for boards mode")
    for scene in scenes:
        for x in scene["shots"]:
            if not x.get("raw") and not board_path(r,x).is_file():
                raise RuntimeError("Missing saved board: "+x["id"])
    memory_report("before LTX")
    event("تحميل أوزان LTX-Video 2B وتشغيل محرك التحريك المحلي")
    api=r.get_api()
    stop=threading.Event()
    def tail():
        # Surface actual sampler/download diagnostics without exposing a web UI.
        log=api[3];offset=0
        while not stop.wait(2):
            try:
                with log.open("r",errors="replace") as f:
                    f.seek(offset);text=f.read();offset=f.tell()
                for line in text.splitlines()[-8:]:
                    if line.strip():print("LTX:",line[-600:],flush=True)
            except OSError:pass
    worker=threading.Thread(target=tail,daemon=True);worker.start()
    allcuts=[];totalshots=sum(len(s["shots"]) for s in scenes);done=0
    try:
        for s in scenes:
            trims=[]
            for x in s["shots"]:
                event(f"تحريك {s['id']} | {x['id']}")
                if x.get("raw"):src=r.IN/x["raw"]
                else:
                    board=board_path(r,x)
                    cached=r.CLIP/(x["id"]+".mp4");meta=cached.with_suffix(".json")
                    if cached.exists() or meta.exists():
                        try:
                            record=json.loads(meta.read_text())
                            valid=valid_clip(cached,x["render_frames"]) and record.get("sha256")==sha(cached) and record.get("source_sha256")==sha(board)
                        except (OSError,ValueError,KeyError):valid=False
                        if not valid:quarantine(r.OUT,cached,meta)
                    src=r.render(api,x,board,int(hashlib.sha256(x["id"].encode()).hexdigest()[:7],16))
                trim=r.CUT/(x["id"]+"_silent.mp4")
                if not valid_clip(trim,x["frames"]):trim_silent(src,trim,x["frames"])
                trims.append(trim);base.copy_checkpoint(trim);done+=1
                progress(done,totalshots,f"{done}/{totalshots} verified shots · {x['id']}")
            target=r.CUT/(s["id"]+"_silent.mp4")
            concat_video(trims,target,sum(x["frames"] for x in s["shots"]));base.copy_checkpoint(target);allcuts.append(target)
    finally:
        stop.set();worker.join(timeout=4)
        if api[2].poll() is None:api[2].terminate();api[2].wait(timeout=30)
    event("المونتاج والصوت والكابتشن المتزامن")
    if a.mode in ("preview","opening"):
        n=sum(x["frames"] for x in scenes[0]["shots"])
        # Preview uses only the corresponding start of the new master.
        temp=out/"preview_silent.mp4";concat_video(allcuts,temp,n)
        audio=work/"audio"
        final=out/("S01_dialogue_preview.mp4" if a.mode=="preview" else "S01_dialogue_opening.mp4")
        compose(work,temp,final,n,preview=True)
    else:
        raw=out/"episode_silent.mp4";concat_video(allcuts,raw,t["total_frames"])
        final=out/"MCV_Khof_EP01_22m58s_DIALOGUE_DRAFT.mp4";compose(work,raw,final,t["total_frames"])
    base.copy_checkpoint(final);print("VERIFIED DRAFT:",final,"visual review required",flush=True)

if __name__=="__main__":main()
