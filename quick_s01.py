"""ComfyUI FLUX.2 Klein -> Wan 2.2 5B: complete 92.292s S01, separate GPU stages."""
import argparse, hashlib, json, math, os, shutil, subprocess, time, uuid, zipfile
from pathlib import Path
import requests
from PIL import Image, ImageOps, ImageDraw
import studio_next as s
from cinema_openfield import plan, ELEMENTS
from opening_v2 import compose_v2
from film_pipeline import ff, frames, valid_clip, concat_video
from board_pack import upload

REV = "quick-s01-r1"
COMFY_REV = "42fcf290e59d10fc02f0ffeda9a2be8232402b88"
GGUF_REV = "6ea2651e7df66d7585f6ffee804b20e92fb38b8a"
s.MODELS["flux_native"] = ("Comfy-Org/flux2-klein-4B","5b3abca5c0dc1ecd4eaf3340868d09063fc1c965","split_files/diffusion_models/flux-2-klein-4b.safetensors",7751105712,"ec3d4e733a771f61c052fb4856c48b336c55eaf2c65487c2a1faeb9bbda7a343")
s.GROUPS["quick_design"] = ("flux_native","qwen","fluxvae")
for key in ("wan4","wan5"):
    s.GROUPS["quick_"+key] = (key,"t5","wanvae")
STYLE = s.STYLE + " Authentic cinematic hand-painted 2D psychological horror anime, late twentieth-century Saudi interiors, realistic anatomy, deliberate lighting, detailed inked hair and expressive eyes."
CAST = {
    "hero": "Khawf, adult Arab man aged twenty, warm tan skin, brown almond eyes, thick dark eyebrows, short tousled black hair, clean shaven, white ankle-length Saudi thobe, dark brown sandals",
    "ammar": "Ammar, mature Arab man, medium olive skin, swept back black hair, full black beard, dark green jacket over cream shirt, dark pants and brown shoes",
}
PANELS = {
    "front": "full body, front view, relaxed neutral stance, hands visible, plain ivory background",
    "three_quarter": "full body three-quarter view, relaxed neutral stance, plain ivory background",
    "side": "full body clean side profile, identical costume and silhouette, plain ivory background",
    "back": "full body back view, same height, hair and clothing, plain ivory background",
    "fear": "head and shoulders, frightened expression, precise identity, plain ivory background",
    "resolve": "head and shoulders, determined expression, precise identity, plain ivory background",
}
def event(t): print("MCV_STATUS",t,flush=True)
def sha(p): return s.sha(p)
def sig(obj): return s.digest([REV,obj])
def atomic_json(path,data):
    tmp=path.with_suffix(".tmp.json");tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2));tmp.replace(path)
def output(work): return work/"progress_quick_s01"
def verify_image(p,size=None):
    with Image.open(p) as im:
        if size and im.size!=tuple(size): raise ValueError(f"Image size {im.size}, expected {size}: {p}")
        im.verify()
def cached(p,identity,size=None):
    try:
        d=json.loads(p.with_suffix(".json").read_text())
        verify_image(p,size)
        return d["signature"]==identity and d["sha256"]==sha(p)
    except Exception: return False
def save_png(src,dst,identity,size):
    dst.parent.mkdir(parents=True,exist_ok=True)
    verify_image(src,size)
    tmp=dst.with_suffix(".tmp.png");shutil.copyfile(src,tmp);tmp.replace(dst)
    atomic_json(dst.with_suffix(".json"),{"signature":identity,"sha256":sha(dst)})
def sheet(paths,dest,cols=3,thumb=(256,352)):
    w,h=thumb; canvas=Image.new("RGB",(cols*w,math.ceil(len(paths)/cols)*(h+22)),(20,23,31));draw=ImageDraw.Draw(canvas)
    for i,p in enumerate(paths):
        with Image.open(p) as im:
            tile=ImageOps.contain(im.convert("RGB"),(w,h))
        x=(i%cols)*w;y=(i//cols)*(h+22);canvas.paste(tile,(x+(w-tile.width)//2,y+(h-tile.height)//2))
        draw.text((x+8,y+h+3),p.parent.name+" / "+p.stem,fill="white")
    dest.parent.mkdir(parents=True,exist_ok=True);canvas.save(dest,quality=92)

def setup_models(work,comfy,phase,key):
    group="quick_design" if phase!="motion" else "quick_"+key
    s.fetch_models(work,group)
    for k in s.GROUPS[group]:
        dest_dir="vae" if k.endswith("vae") else "text_encoders" if k in ("qwen","t5") else "diffusion_models"
        p=s.model_path(work,k).resolve();d=comfy/"models"/dest_dir/p.name;d.parent.mkdir(parents=True,exist_ok=True)
        if d.is_symlink():
            if d.resolve()!=p: raise RuntimeError("Unexpected model link: "+str(d))
        elif d.exists(): raise RuntimeError("Unexpected existing model: "+str(d))
        else:d.symlink_to(p)

class Server:
    def __init__(self,comfy,folder):
        self.comfy=comfy;self.folder=folder;self.url="http://127.0.0.1:8199";self.proc=None
    def __enter__(self):
        s.resources(self.folder)
        self.log=open(self.folder/"comfy.log","ab",buffering=0)
        cmd=[os.sys.executable,"-u","main.py","--listen","127.0.0.1","--port","8199","--lowvram","--reserve-vram","2","--force-fp16","--disable-dynamic-vram","--disable-async-offload","--disable-pinned-memory","--disable-comfy-compiler","--disable-xformers","--disable-partner-nodes","--disable-auto-launch","--cache-none","--disable-all-custom-nodes","--whitelist-custom-nodes","ComfyUI-GGUF"]
        self.proc=subprocess.Popen(cmd,cwd=self.comfy,stdout=self.log,stderr=subprocess.STDOUT)
        try:
            for _ in range(120):
                if self.proc.poll() is not None:raise RuntimeError("ComfyUI exited; inspect comfy.log")
                try:
                    r=requests.get(self.url+"/object_info",timeout=3)
                    if r.ok:
                        self.info=r.json();return self
                except requests.RequestException:pass
                time.sleep(2)
            raise RuntimeError("ComfyUI startup timeout")
        except BaseException:self.__exit__(None,None,None);raise
    def __exit__(self,*args):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:self.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
        self.log.close()
        if args and args[0] is not None:
            print((self.folder/"comfy.log").read_text(errors="replace")[-12000:],flush=True)
    def ref(self,p):
        name="mcv_"+sha(p)[:24]+".png";d=self.comfy/"input"/name;d.parent.mkdir(parents=True,exist_ok=True)
        if not d.exists():
            with Image.open(p) as im:
                im=ImageOps.contain(im.convert("RGB"),(768,768))
                im.save(d)
        return name
    def run(self,g):
        for node in g.values():
            typ=node["class_type"]
            if typ not in self.info:raise RuntimeError("Missing ComfyUI node: "+typ)
            required=self.info[typ].get("input",{}).get("required",{})
            if set(required)-set(node["inputs"]):raise RuntimeError("Missing required parameters for "+typ+": "+str(set(required)-set(node["inputs"])))
        r=requests.post(self.url+"/prompt",json={"prompt":g,"client_id":uuid.uuid4().hex},timeout=30)
        if not r.ok:raise RuntimeError("ComfyUI rejected workflow: "+r.text[:5000])
        pid=r.json()["prompt_id"];t=time.monotonic();last=0
        while True:
            if self.proc.poll() is not None:raise RuntimeError("ComfyUI exited during inference. Saved checkpoints remain; inspect comfy.log.")
            h=requests.get(self.url+"/history/"+pid,timeout=30);h.raise_for_status()
            if pid in (data:=h.json()):
                record=data[pid]
                if record.get("status",{}).get("status_str")!="success":raise RuntimeError(str(record.get("status"))[-4000:])
                paths=[]
                for v in record["outputs"].values():
                    for i in v.get("images",[]):
                        p=(self.comfy/"output"/i.get("subfolder","")/i["filename"]).resolve()
                        if not p.is_relative_to((self.comfy/"output").resolve()):raise RuntimeError("Unsafe output path")
                        paths.append(p)
                if not paths:raise RuntimeError("ComfyUI produced no images")
                return paths
            elapsed=int(time.monotonic()-t)
            if elapsed-last>=30:
                last=elapsed; print("GPU inference running:",elapsed,"s",flush=True)
                with open(self.folder/"comfy.log","rb") as log:
                    log.seek(max(0,log.seek(0,2)-2048)); print(log.read().decode("utf-8","replace").splitlines()[-5:],flush=True)
                s.resources(self.folder,check=False)
            time.sleep(3)

def graph_builder():
    g={}
    def node(typ,**inputs):
        i=str(len(g)+1);g[i]={"class_type":typ,"inputs":inputs};return [i,0]
    return g,node
def modelname(k): return Path(s.MODELS[k][2]).name
def flux_graph(prompt,refs,size,seed):
    g,n=graph_builder()
    model=n("UNETLoader",unet_name=modelname("flux_native"),weight_dtype="default")
    clip=n("CLIPLoaderGGUF",clip_name=modelname("qwen"),type="flux2")
    vae=n("VAELoader",vae_name=modelname("fluxvae"))
    pos=n("CLIPTextEncode",clip=clip,text=prompt)
    neg=n("ConditioningZeroOut",conditioning=pos)
    for ref in refs:
        latent=n("VAEEncode",pixels=n("LoadImage",image=ref),vae=vae)
        pos=n("ReferenceLatent",conditioning=pos,latent=latent)
    latent=n("EmptyFlux2LatentImage",width=size[0],height=size[1],batch_size=1)
    result=n("KSampler",model=model,seed=seed,steps=4,cfg=1.,sampler_name="euler",scheduler="simple",positive=pos,negative=neg,latent_image=latent,denoise=1.)
    n("SaveImage",images=n("VAEDecode",samples=result,vae=vae),filename_prefix="mcv_quick/"+uuid.uuid4().hex)
    return g
def wan_graph(prompt,ref,count,seed,key):
    g,n=graph_builder()
    model=n("ModelSamplingSD3",model=n("UnetLoaderGGUF",unet_name=modelname(key)),shift=3.)
    clip=n("CLIPLoaderGGUF",clip_name=modelname("t5"),type="wan")
    vae=n("VAELoader",vae_name=modelname("wanvae"))
    pos=n("CLIPTextEncode",clip=clip,text=prompt)
    neg=n("CLIPTextEncode",clip=clip,text=s.NEG+", frozen image, poor motion, melting faces")
    latent=n("Wan22ImageToVideoLatent",vae=vae,width=576,height=320,length=count,batch_size=1,start_image=n("LoadImage",image=ref))
    result=n("KSampler",model=model,seed=seed,steps=20,cfg=6.,sampler_name="euler",scheduler="simple",positive=pos,negative=neg,latent_image=latent,denoise=1.)
    n("SaveImage",images=n("VAEDecodeTiled",samples=result,vae=vae,tile_size=256,overlap=64,temporal_size=16,temporal_overlap=4),filename_prefix="mcv_quick/"+uuid.uuid4().hex)
    return g
def render_image(server,dst,prompt,refs,size,seed):
    identity=sig([prompt,[sha(p) for p in refs],size,seed,COMFY_REV,GGUF_REV])
    if cached(dst,identity,size):print("Checkpoint verified",dst.name,flush=True);return
    result=server.run(flux_graph(prompt,[server.ref(p) for p in refs],size,seed))
    if len(result)!=1:raise RuntimeError("Expected one generated image")
    save_png(result[0],dst,identity,size);result[0].unlink()
def cast(work,comfy,key):
    out=output(work);setup_models(work,comfy,"cast",key)
    all_paths=[]
    with Server(comfy,out) as server:
        for j,(name,desc) in enumerate(CAST.items()):
            paths=[]
            for i,(panel,pose) in enumerate(PANELS.items()):
                event(f"تصميم {name} / {panel}")
                d=out/"cast"/name/(panel+".png")
                refs=[] if i==0 else [paths[0]]
                render_image(server,d,STYLE+" "+desc+". "+pose+". Match reference identity exactly, only change requested view or expression.",refs,(512,704),7210+j*100+i)
                paths.append(d)
            sheet(paths,out/(name+"_sheet.jpg"));all_paths+=paths
    sheet(all_paths,out/"Character_review.jpg",cols=4)
def boards(work,comfy,key):
    out=output(work);rows=plan(work);setup_models(work,comfy,"boards",key)
    paths=[]
    with Server(comfy,out) as server:
        loc={}
        for j,name in enumerate(("threshold","lane","family")):
            event("تصميم المكان "+name)
            p=out/"locations"/(name+".png")
            render_image(server,p,STYLE+" Empty setting, "+ELEMENTS[name][2]+". Wide view, no people, no titles.",[],(768,432),4450+j)
            loc[name]=p
        for j,row in enumerate(rows):
            event(f"رسم الكادر {j+1}/{len(rows)}")
            handles=[x[1:] for x in row["mentions"].split()]
            refs=[];desc=[]
            for name in handles:
                if name in CAST:
                    refs.append(out/"cast"/name/"front.png");desc.append(CAST[name])
                elif name in loc:
                    # two-person framing already has two identity references; avoid a third on T4.
                    if len(refs)<2:refs.append(loc[name])
                    desc.append(ELEMENTS[name][2])
                elif name=="child":
                    p=work/"source/inputs/EP01_Assets"/ELEMENTS[name][3]
                    if p.exists():refs.append(p)
                    desc.append(ELEMENTS[name][2])
                else:desc.append(ELEMENTS[name][2])
            p=out/"boards"/(row["id"]+".png")
            render_image(server,p,STYLE+" "+", ".join(desc)+". "+row["description"]+". Strict visual continuity, identity from reference images, 16:9 composed anime film frame.",refs[:2],(768,432),row["seed"])
            paths.append(p)
    sheet(paths,out/"Board_review.jpg",cols=3,thumb=(320,180))
def split(n,max_frames=72):
    parts=math.ceil(n/max_frames)
    return [n//parts+(i<n%parts) for i in range(parts)]
def native_frames(n):return math.ceil(n*16/24/4)*4+1
def valid_part(dst,last,identity,n):
    try:
        d=json.loads(dst.with_suffix(".json").read_text());verify_image(last,(576,320))
        return d=={"signature":identity,"video_sha":sha(dst),"last_sha":sha(last)} and valid_clip(dst,n)
    except Exception:return False
def motion(work,comfy,key,first_only=False):
    out=output(work);rows=plan(work);setup_models(work,comfy,"motion",key)
    if first_only:rows=rows[:1]
    files=[];total=sum(r["frames"] for r in rows);done=0
    with Server(comfy,out) as server:
        for row in rows:
            ref=out/"boards"/(row["id"]+".png");verify_image(ref,(768,432))
            for i,n in enumerate(split(row["frames"])):
                event(f"تحريك {row['id']} / {i+1} · {done}/{total} frames")
                dst=out/"motion"/key/(row["id"]+f"_{i+1:02}.mp4");dst.parent.mkdir(parents=True,exist_ok=True)
                last=dst.with_suffix(".png")
                prompt=row["motion_prompt"]+" Hand-drawn 2D anime, same face and costume, consistent lighting, controlled natural motion, no cut, no morphing."
                identity=sig([sha(ref),prompt,n,key,row["seed"]+i,COMFY_REV,GGUF_REV])
                if not valid_part(dst,last,identity,n):
                    count=native_frames(n);paths=server.run(wan_graph(prompt,server.ref(ref),count,row["seed"]+i,key))
                    if len(paths)!=count:raise RuntimeError(f"Expected {count} generated frames, got {len(paths)}")
                    temp=dst.parent/(dst.stem+"_frames");temp.mkdir(exist_ok=True)
                    for k,p in enumerate(paths):
                        verify_image(p,(576,320));shutil.copyfile(p,temp/f"{k:04}.png")
                    tmp=dst.with_suffix(".tmp.mp4")
                    ff("-framerate","16","-i",temp/"%04d.png","-vf",f"fps=24,trim=end_frame={n},setpts=PTS-STARTPTS","-frames:v",n,"-c:v","libx264","-threads","2","-crf","18","-pix_fmt","yuv420p",tmp)
                    if not valid_clip(tmp,n):raise RuntimeError("Part frame count mismatch")
                    tmp.replace(dst)
                    # Extract the actual final displayed frame, not the unused tail of the native sequence.
                    ff("-i",dst,"-vf",f"select=eq(n\\,{n-1})","-frames:v","1",last)
                    atomic_json(dst.with_suffix(".json"),{"signature":identity,"video_sha":sha(dst),"last_sha":sha(last)})
                    shutil.rmtree(temp)
                    for p in paths:p.unlink()
                ref=last;files.append(dst);done+=n
                s.progress(done,total,row["id"])
    event("تركيب الصوت الأصلي والكابتشن المتزامن")
    video=out/(f"silent_{key}_{total}.mp4");concat_video(files,video,total)
    final=out/(f"S01_{key}_{total}frames.mp4");compose_v2(work,video,final,total)
    print("Verified video:",final,frames(final),flush=True)
def package(work,key,first_only):
    out=output(work);total=plan(work)[0]["frames"] if first_only else 2215
    final=out/f"S01_{key}_{total}frames.mp4"
    if frames(final)!=(total,1152,640,"24/1"):raise RuntimeError("Final output missing or not verified")
    archive=out/f"MCV_S01_{key}_{total}.zip"
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for p in [final,out/"hero_sheet.jpg",out/"ammar_sheet.jpg",out/"Board_review.jpg"]:
            z.write(p,p.name)
    upload(archive)
def main():
    p=argparse.ArgumentParser();p.add_argument("--stage",choices=["cast","boards","motion","upload"],required=True);p.add_argument("--work",type=Path,required=True);p.add_argument("--comfy",type=Path,required=True);p.add_argument("--quant",choices=["wan4","wan5"],default="wan4");p.add_argument("--first-only",action="store_true")
    a=p.parse_args();a.work=a.work.resolve();a.comfy=a.comfy.resolve();output(a.work).mkdir(parents=True,exist_ok=True)
    if a.stage=="upload":package(a.work,a.quant,a.first_only)
    elif a.stage=="motion":motion(a.work,a.comfy,a.quant,a.first_only)
    else:globals()[a.stage](a.work,a.comfy,a.quant)
if __name__=="__main__":main()
