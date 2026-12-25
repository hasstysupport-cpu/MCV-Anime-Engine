"""Scene-by-scene second-pass production: only S01, 92.29 seconds.
Separate CUDA processes; preserve original boards and clips. No paid API.
"""
import argparse, hashlib, json, os, subprocess, sys, time
from pathlib import Path
from film_pipeline import (ANIMAGINE, ANIMAGINE_REV, atomic_json, import_renderer,
    quarantine, valid_clip, trim_silent, concat_video, ff, frames, memory_report)
from film_pack import event, progress, sha

W,H=1152,640
STYLE="2D anime film still, precise ink lines, cel shading, subdued blue gray night, suspense"
NEG="lowres, bad anatomy, extra fingers, duplicate person, mask, clock, ornate palace, magic aura, text, watermark, 3d render"
REV="opening-v2-r1"
# Boundaries follow the measured dialogue starts; longer narration is divided
# at short visual beats, not imagined word-level timing.
SHOT_SPECS=[
 (0,"door","Close insert, one plain brass lever handle on a dark wooden door, one man's hand hovering above handle, no contact",None,"A hand hesitates beside the plain metal lever. Fingers tremble slightly, no contact, locked camera."),
 (6.07,"ammar","Adult bearded man, dark green jacket, stern warning, dim ordinary room, looking screen right","AMMAR","The bearded man holds his gaze to screen right, makes a small warning gesture, restrained jaw movement. Fixed framing."),
 (8.523,"hero","Young adult man, tousled black hair, beige jacket, worried expression, looking screen left","HERO","The young man glances left, takes a breath, eyebrows tense. Subtle head and jaw motion, fixed framing."),
 (15.841,"ammar","Adult bearded man, dark green jacket, firm worried look, looking screen right","AMMAR","He stiffens slightly and holds his gaze screen right. Minimal jaw motion, no camera movement."),
 (18.489,"hero","Young adult man, tousled black hair, beige jacket, skeptical glance toward open door","HERO","He glances sideways and back, very small expression change. Keep both eyes and hair stable."),
 (21.993,"ammar","Adult bearded man, dark green jacket, urgent expression, looking screen right","AMMAR","Eyes narrow slightly, a quiet warning. Subtle jaw movement, locked camera."),
 (26.634,"hero","Young adult man, tousled black hair, beige jacket, uneasy defiant face, looking screen left","HERO","He breathes, raises eyebrows slightly, then settles. Restrained jaw movement. No large head turn."),
 (34.150,"ammar","Adult bearded man, dark green jacket, serious expression and still shoulders","AMMAR","A slow blink and slight nod, restrained jaw movement. Same angle and lighting."),
 (41.913,"hero","Young adult man, black hair, beige jacket, frightened eyes and tense shoulders","HERO","His eyes widen slightly, then become still. Minimal motion, fixed camera."),
 (44.433,"threshold","Ordinary small Saudi home interior at night, single half-open wooden door, simple plaster walls, dark empty lane beyond",None,"The open door remains fixed. A small curtain moves in a draft, shadows shift gently. No figures."),
 (53.0,"lane","Empty narrow old Saudi residential alley, plain plaster houses, nighttime, one dim lamp, no people",None,"A little dust moves through the light; slow restrained forward camera drift. Buildings remain rigid."),
 (61.8,"book","An old worn closed brown leather book on ordinary wooden table, simple unmarked cover, no illustrations",None,"A soft light moves over the closed book, stationary cover and table. No page turning."),
 (70.8,"child","Small Arab boy, short messy black hair, blue sweater, quiet thoughtful look, warm modest family room","CHILD","The boy looks down and blinks, quiet breathing. Closed mouth, stable hair and eyes."),
 (80.558,"credit_a","Atmospheric plain dark wooden desk, closed leather book and one dim lamp, empty space in center",None,"The lamp casts subtle moving shadows, the closed book stays motionless."),
 (86.0,"credit_b","Wide quiet modest old family living room, dusk through window, simple shelves and woven rug",None,"Curtain shifts gently in a draft, room remains empty and still, subtle lighting change."),
]

def scene_plan(work):
    s=json.loads((Path(work)/"audio/timeline.json").read_text())["scenes"][0]
    if s["id"]!="S01" or s["start_frame"]!=0 or s["end_frame"]!=2215:
        raise RuntimeError("Unexpected S01 audio timeline")
    starts=[round(x[0]*24) for x in SHOT_SPECS]+[s["end_frame"]]
    rows=[]
    for i,((_,name,desc,ref,motion),a,b) in enumerate(zip(SHOT_SPECS,starts,starts[1:])):
        n=b-a
        if not 1<=n<=240:raise RuntimeError("Invalid shot length")
        rows.append(dict(id=f"V2_S01_{i+1:03}",start_frame=a,end_frame=b,frames=n,
            render_frames=((n+7)//8)*8+1,role=ref or name,reference=ref,
            image_prompt=desc+", "+STYLE,negative=NEG,motion_prompt=motion,
            seed=19470+i*37,revision=REV))
    assert sum(x["frames"] for x in rows)==2215
    return rows

def sign(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def valid_board(p,signature):
    from PIL import Image
    try:
        data=json.loads(p.with_suffix(".json").read_text())
        with Image.open(p) as im:
            if im.size!=(W,H):return False
            im.verify()
        return data["signature"]==signature and data["sha256"]==sha(p)
    except (OSError,ValueError,KeyError):return False

def portrait_canvas(src):
    """Keep the complete portrait, avoiding a crop through eyes or hair."""
    from PIL import Image,ImageOps,ImageFilter
    with Image.open(src) as im:
        im=im.convert("RGB")
        fg=ImageOps.contain(im,(W,H),Image.Resampling.LANCZOS)
        x=(W-fg.width)//2; y=(H-fg.height)//2
        bg=Image.new("RGB",(W,H),(27,30,35))
        # Extend outer edge strips, not facial pixels; soften the portrait seam.
        strip=max(2,fg.width//12)
        left=fg.crop((0,0,strip,fg.height)).resize((x,H)).filter(ImageFilter.GaussianBlur(18))
        right=fg.crop((fg.width-strip,0,fg.width,fg.height)).resize((W-x-fg.width,H)).filter(ImageFilter.GaussianBlur(18))
        bg.paste(left,(0,0));bg.paste(right,(x+fg.width,0));bg.paste(fg,(x,y))
        return bg

def board_dir(work):return Path(work)/"progress_opening_v2"

def spec_for(work,rows,i):
    """Reuse the first generated portrait for the same character rather than
    using independent high-denoise redraws. Bind cache to actual input hashes."""
    x=rows[i];ref=x["reference"];source=None
    if ref:
        prev=next((v for v in rows[:i] if v["reference"]==ref),None)
        source=(board_dir(work)/"boards"/(prev["id"]+".png")) if prev else (Path(work)/"source/inputs/EP01_Assets/cast"/(ref+".png"))
        return source, (.28 if prev else .36),sign(dict(row=x,anchor=sha(source),strength=.28 if prev else .36))
    return None,None,sign(x)

def make_boards(work):
    from PIL import Image,ImageDraw,ImageOps
    import torch,gc
    from huggingface_hub import snapshot_download
    from diffusers import StableDiffusionXLPipeline,StableDiffusionXLImg2ImgPipeline,EulerAncestralDiscreteScheduler
    rows=scene_plan(work);out=board_dir(work);out.mkdir(exist_ok=True)
    d=out/"boards";d.mkdir(exist_ok=True);atomic_json(out/"shot_plan.json",rows)
    restore_backups(work)
    try:
        verify_boards(work,rows)
    except (OSError,ValueError,RuntimeError,KeyError):
        pass
    else:
        if (out/"S01_board_review.jpg").is_file():
            progress(len(rows),len(rows),"All V2 boards verified; no image model reload")
            return
    event("تحميل Animagine XL 4.0 لرسم S01 فقط")
    model=snapshot_download(ANIMAGINE,revision=ANIMAGINE_REV,allow_patterns=["model_index.json","scheduler/*","text_encoder/*","text_encoder_2/*","tokenizer/*","tokenizer_2/*","unet/*","vae/*"],max_workers=2)
    completed=0
    for use_ref in (False,True):
        cls=StableDiffusionXLImg2ImgPipeline if use_ref else StableDiffusionXLPipeline
        pipe=cls.from_pretrained(model,torch_dtype=torch.float16,use_safetensors=True,add_watermarker=False)
        pipe.scheduler=EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)
        pipe.enable_model_cpu_offload();pipe.vae.enable_slicing()
        try:
            for i,x in enumerate(rows):
                if bool(x["reference"])!=use_ref:continue
                src,strength,sig=spec_for(work,rows,i);dst=d/(x["id"]+".png")
                if valid_board(dst,sig):
                    completed+=1;progress(completed,len(rows),x["id"]+" checkpoint");continue
                quarantine(out,dst,dst.with_suffix(".json"))
                # Fail visibly instead of silently truncating the prompt at 77 tokens.
                for tokenizer in (pipe.tokenizer,pipe.tokenizer_2):
                    for key in ("image_prompt","negative"):
                        if len(tokenizer(x[key],truncation=False)["input_ids"])>tokenizer.model_max_length:
                            raise RuntimeError(f"{x['id']} {key} exceeds tokenizer limit; shorten prompt")
                event("رسم "+x["id"])
                kw=dict(prompt=x["image_prompt"],negative_prompt=x["negative"],num_inference_steps=28,guidance_scale=5,generator=torch.Generator("cpu").manual_seed(x["seed"]))
                def step(p,j,t,k):
                    print(f"Image diffusion step {j+1}",flush=True);return k
                kw["callback_on_step_end"]=step
                if src:
                    if src.parent==d:
                        with Image.open(src) as im: anchor=im.convert("RGB")
                    else:anchor=portrait_canvas(src)
                    kw.update(image=anchor,strength=strength)
                else:kw.update(width=W,height=H)
                with torch.inference_mode():im=pipe(**kw).images[0]
                temp=dst.with_suffix(".tmp.png");im.save(temp)
                with Image.open(temp) as check:
                    if check.size!=(W,H):raise RuntimeError("Unexpected board resolution")
                    check.verify()
                temp.replace(dst);atomic_json(dst.with_suffix(".json"),dict(signature=sig,sha256=sha(dst),shot=x,visual_status="unreviewed"))
                backup(work,dst,dst.with_suffix(".json"))
                completed+=1;progress(completed,len(rows),x["id"])
        finally:
            del pipe;gc.collect();torch.cuda.empty_cache()
    sheet=Image.new("RGB",(960,((len(rows)+2)//3)*198),(15,20,30));draw=ImageDraw.Draw(sheet)
    for i,x in enumerate(rows):
        with Image.open(d/(x["id"]+".png")) as im:
            sheet.paste(ImageOps.fit(im,(316,176)),((i%3)*320+2,(i//3)*198))
        draw.text(((i%3)*320+4,(i//3)*198+178),x["id"]+" "+x["role"],fill="white")
    sheet.save(out/"S01_board_review.jpg",quality=94);backup(work,out/"S01_board_review.jpg")

def backup(work,*paths):
    root=os.environ.get("MCV_BACKUP_DIR")
    if not root:return
    import shutil
    for p in paths:
        target=Path(root)/"opening_v2"/p.relative_to(board_dir(work));target.parent.mkdir(parents=True,exist_ok=True)
        tmp=target.with_suffix(target.suffix+".part");shutil.copy2(p,tmp)
        if sha(tmp)!=sha(p):raise RuntimeError("Backup hash mismatch")
        tmp.replace(target)

def restore_backups(work):
    root=os.environ.get("MCV_BACKUP_DIR")
    if not root:return
    import shutil
    src_root=Path(root)/"opening_v2";out=board_dir(work)
    if not src_root.is_dir():return
    for sub in ("boards","clips","cuts"):
        for p in (src_root/sub).glob("*"):
            if not p.is_file() or p.suffix not in (".png",".json",".mp4"):continue
            target=out/sub/p.name;target.parent.mkdir(parents=True,exist_ok=True)
            if target.exists():continue
            tmp=target.with_suffix(target.suffix+".part");shutil.copy2(p,tmp)
            if sha(tmp)!=sha(p):raise RuntimeError("Restored checkpoint hash mismatch")
            tmp.replace(target)
    review=src_root/"S01_board_review.jpg"
    if review.is_file() and not (out/review.name).exists():shutil.copy2(review,out/review.name)

def verify_boards(work,rows):
    d=board_dir(work)/"boards"
    for i,x in enumerate(rows):
        _,_,sig=spec_for(work,rows,i)
        if not valid_board(d/(x["id"]+".png"),sig):raise RuntimeError("Missing or stale V2 board: "+x["id"])

def compose_v2(work,video,dest,total):
    # Native 576x320 motion, Lanczos display enlargement only, subtitles AFTER enlargement.
    # Existing measured caption times remain unchanged.
    tmp=dest.with_suffix(".tmp.mp4")
    style="FontName=Noto Sans Arabic,FontSize=31,PrimaryColour=&H00FFFFFF,OutlineColour=&H00111111,Outline=2.5,BorderStyle=1,Alignment=2,MarginV=18,MarginL=22,MarginR=22"
    ff("-i",video,"-i",Path(work)/"audio/master.flac","-map","0:v:0","-map","1:a:0",
       "-vf",f"scale=1152:640:flags=lanczos,subtitles={Path(work)/'audio/captions.srt'}:force_style='{style}'",
       "-frames:v",total,"-c:v","libx264","-threads","2","-crf","18","-pix_fmt","yuv420p",
       "-c:a","aac","-b:a","160k","-t",total/24,"-movflags","+faststart",tmp)
    if frames(tmp)!=(total,1152,640,"24/1"):raise RuntimeError("Final video dimensions or duration mismatch")
    streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(tmp)],text=True))
    if not any(s["codec_type"]=="audio" for s in streams["streams"]):raise RuntimeError("Missing synced audio")
    if abs(float(streams["format"]["duration"])-total/24)>.12:raise RuntimeError("Final length mismatch")
    tmp.replace(dest)

def motion(work):
    import threading
    out=board_dir(work);rows=scene_plan(work);restore_backups(work);verify_boards(work,rows)
    r,base=import_renderer(Path(work)/"source",out)
    # r.render's backup targets are relative to its output. Isolate V2 backups.
    if os.environ.get("MCV_BACKUP_DIR"):
        original=os.environ["MCV_BACKUP_DIR"]
        os.environ["MCV_BACKUP_DIR"]=str(Path(original)/"opening_v2")
    else:original=None
    event("تحميل LTX 2B بعد تحرير نموذج الرسم");memory_report("before V2 LTX")
    api=r.get_api()
    stop=threading.Event()
    def tail():
        offset=0
        while not stop.wait(2):
            try:
                with api[3].open("r",errors="replace") as f:
                    f.seek(offset);txt=f.read();offset=f.tell()
                for line in txt.splitlines()[-8:]:
                    if line.strip():print("LTX:",line[-500:],flush=True)
            except OSError:pass
    thread=threading.Thread(target=tail,daemon=True);thread.start()
    cuts=[]
    try:
        for i,x in enumerate(rows):
            event("تحريك "+x["id"]);src=r.BOARD/(x["id"]+".png")
            movie=r.CLIP/(x["id"]+".mp4");meta=movie.with_suffix(".json")
            if movie.exists() or meta.exists():
                try:
                    m=json.loads(meta.read_text());g=m["graph"]
                    good=(valid_clip(movie,x["render_frames"]) and m["sha256"]==sha(movie)
                          and m["source_sha256"]==sha(src) and m["seed"]==x["seed"]
                          and g["3"]["inputs"]["text"]==x["motion_prompt"])
                except (OSError,ValueError,KeyError):good=False
                if not good:quarantine(out,movie,meta,r.CUT/(x["id"]+"_silent.mp4"))
            movie=r.render(api,x,src,x["seed"])
            cut=r.CUT/(x["id"]+"_silent.mp4")
            # Re-encode to prevent any stale trimmed file from a changed prompt.
            trim_silent(movie,cut,x["frames"]);base.copy_checkpoint(cut);cuts.append(cut)
            progress(i+1,len(rows),x["id"])
    finally:
        stop.set();thread.join(timeout=4)
        if api[2].poll() is None:api[2].terminate();api[2].wait(timeout=30)
        if original is not None:os.environ["MCV_BACKUP_DIR"]=original
    event("دمج S01 والصوت والكابتشن")
    silent=out/"S01_native_silent.mp4";concat_video(cuts,silent,2215)
    dest=out/"S01_V2_92s.mp4";compose_v2(work,silent,dest,2215)
    backup(work,dest,silent)
    print("VERIFIED TECHNICAL EXPORT (visual review pending):",dest,flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument("--work",required=True);p.add_argument("--phase",choices=["plan","boards","motion"],required=True);a=p.parse_args()
    work=Path(a.work).resolve()
    if a.phase=="plan":
        print(json.dumps(scene_plan(work),ensure_ascii=False,indent=2));return
    if a.phase=="boards":make_boards(work)
    else:motion(work)
if __name__=="__main__":main()
