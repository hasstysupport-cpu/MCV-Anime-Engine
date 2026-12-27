"""Generic ComfyUI adapter extracted from the existing MCV pilot.
No story or project assets are imported. Uses the existing pinned weight registry.
"""
import hashlib, json, math, os, shutil, subprocess, time, uuid
from pathlib import Path
import requests
from PIL import Image, ImageOps, ImageDraw
import studio_next as s
REV = "studio-r1"
COMFY_REV = "42fcf290e59d10fc02f0ffeda9a2be8232402b88"
GGUF_REV = "6ea2651e7df66d7585f6ffee804b20e92fb38b8a"
s.MODELS["flux_native"] = ("Comfy-Org/flux2-klein-4B","5b3abca5c0dc1ecd4eaf3340868d09063fc1c965","split_files/diffusion_models/flux-2-klein-4b.safetensors",7751105712,"ec3d4e733a771f61c052fb4856c48b336c55eaf2c65487c2a1faeb9bbda7a343")
s.GROUPS["quick_design"] = ("flux_native","qwen","fluxvae")
for key in ("wan4","wan5"):
    s.GROUPS["quick_"+key] = (key,"t5","wanvae")
def event(t): print("MCV_STATUS",t,flush=True)

def sha(p): return s.sha(p)

def sig(obj): return s.digest([REV,obj])

def atomic_json(path,data):
    tmp=path.with_suffix(".tmp.json");tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2));tmp.replace(path)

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
    work.mkdir(parents=True,exist_ok=True)
    missing=0
    for k in s.GROUPS[group]:
        file=s.model_path(work,k); size=s.MODELS[k][3]
        if not file.is_file() or file.stat().st_size!=size:
            missing+=size
    if shutil.disk_usage(work).free < missing + 5*2**30:
        raise RuntimeError(f"Not enough disk: {missing/2**30:.2f} GiB missing model files plus 5 GiB reserve")
    os.environ.setdefault("HF_HUB_DISABLE_XET","1")
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY","1")
    os.environ.setdefault("OMP_NUM_THREADS","2")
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
                if record.get("status",{}).get("status_str")!="success":
                    status=record.get("status",{})
                    for item in status.get("messages",[]):
                        if isinstance(item,list) and len(item)>1 and isinstance(item[1],dict) and item[1].get("exception_message"):
                            print("COMFY ERROR",item[1].get("node_type"),item[1]["exception_message"],flush=True)
                    raise RuntimeError(str(status)[-12000:])
                paths=[]
                for v in record["outputs"].values():
                    for i in v.get("images",[]):
                        p=(self.comfy/"output"/i.get("subfolder","")/i["filename"]).resolve()
                        if not p.is_relative_to((self.comfy/"output").resolve()):raise RuntimeError("Unsafe output path")
                        paths.append(p)
                if not paths:raise RuntimeError("ComfyUI produced no images")
                return paths
            elapsed=int(time.monotonic()-t)
            if elapsed>2700:raise RuntimeError("Shot timed out after 45 minutes; earlier checkpoints retained.")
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

def wan_graph(prompt,ref,count,seed,key,negative="",steps=20):
    g,n=graph_builder()
    model=n("ModelSamplingSD3",model=n("UnetLoaderGGUF",unet_name=modelname(key)),shift=3.)
    clip=n("CLIPLoaderGGUF",clip_name=modelname("t5"),type="wan")
    vae=n("VAELoader",vae_name=modelname("wanvae"))
    pos=n("CLIPTextEncode",clip=clip,text=prompt)
    neg=n("CLIPTextEncode",clip=clip,text=negative)
    latent=n("Wan22ImageToVideoLatent",vae=vae,width=576,height=320,length=count,batch_size=1,start_image=n("LoadImage",image=ref))
    result=n("KSampler",model=model,seed=seed,steps=steps,cfg=6.,sampler_name="euler",scheduler="simple",positive=pos,negative=neg,latent_image=latent,denoise=1.)
    n("SaveImage",images=n("VAEDecodeTiled",samples=result,vae=vae,tile_size=256,overlap=64,temporal_size=16,temporal_overlap=4),filename_prefix="mcv_quick/"+uuid.uuid4().hex)
    return g

def render_image(server,dst,prompt,refs,size,seed):
    identity=sig([prompt,[sha(p) for p in refs],size,seed,COMFY_REV,GGUF_REV])
    if cached(dst,identity,size):print("Checkpoint verified",dst.name,flush=True);return
    result=server.run(flux_graph(prompt,[server.ref(p) for p in refs],size,seed))
    if len(result)!=1:raise RuntimeError("Expected one generated image")
    save_png(result[0],dst,identity,size);result[0].unlink()
