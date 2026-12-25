"""Local OpenField asset-locking + SDXL IP-Adapter shot generation for Colab T4.
The upstream registry is vendored under MIT. No paid provider or remote inference.
All S01 images use a fresh, full-canvas diffusion latent, never padded portraits.
"""
import argparse,json,os,subprocess,threading,sys,time
from pathlib import Path
from film_pack import event,progress,sha
from film_pipeline import ANIMAGINE, ANIMAGINE_REV, atomic_json, import_renderer, quarantine, valid_clip, trim_silent, concat_video
from opening_v2 import scene_plan, sign, compose_v2
from PIL import Image,ImageOps,ImageDraw
W,H=1152,640
IP_REPO="h94/IP-Adapter"
IP_REV="018e402774aeeddd60609b4ecdb7e298259dc729"
IP_WEIGHT="ip-adapter-plus_sdxl_vit-h.safetensors"
REV="openfield-local-v1"
STYLE="masterpiece, best quality, cinematic 2D anime, cel shading, detailed painted backgrounds, expressive ink lines, muted colors"
NEG="photo, photorealistic, 3d, live action, split screen, collage, blurry bars, lowres, malformed anatomy, watermark, text, ornate palace, magic aura"
# Element descriptions are stable production identities, not invented facts about the novel.
ELEMENTS={
 "hero":("character","خوف (البالغ)","adult Arab man, tousled black hair, brown eyes, beige jacket, dark shirt","cast/HERO.png"),
 "ammar":("character","عمار","older Arab man, swept-back black hair, full black beard, dark green jacket, cream shirt","cast/AMMAR.png"),
 "child":("character","خوف (الطفل)","young Arab boy, short messy black hair, brown eyes, blue sweater","cast/CHILD.png"),
 "threshold":("location","غرفة العتبة","modest old Saudi interior at night, plaster walls, single wooden door, dim lamp, deep shadows",None),
 "lane":("location","الحارة","empty narrow Saudi residential lane, plaster houses, low sodium light, night",None),
 "family":("location","بيت العائلة","modest 1970s Saudi family room, woven rug, wooden shelves, warm daylight",None),
 "book":("prop","الكتاب","closed worn brown leather book, plain cover, no face or illustration",None),
}
# Same room and wardrobe across the complete conversation; different camera
# compositions, speaker reactions, and one establishing shot with both people.
SHOT_DESIGN=[
 ("@hero @ammar @threshold","wide two shot, hero on left, Ammar on right, open doorway between them, both tense","Both men hold their positions, hero inches toward the doorway, Ammar watches. Stable full-body anatomy, fixed wide camera.",["left","right","all"]),
 ("@ammar @threshold","medium shot, Ammar on right facing left, warning hand, door frame behind","Small warning hand gesture, restrained jaw movement, calm stern gaze, fixed camera.",["right","all"]),
 ("@hero @threshold","medium close shot, hero on left facing right, tense eyebrows","The man looks toward Ammar, then toward the door, subtle head and jaw movement.",["left","all"]),
 ("@ammar @threshold","medium close shot, Ammar on right facing left, firm expression","Ammar stops his gesture and looks steadily at the man, minimal jaw motion.",["right","all"]),
 ("@hero @threshold","medium side shot, hero at left looking right toward the empty doorway","He turns eyes toward the empty lane and then back, restrained motion.",["left","all"]),
 ("@ammar @threshold","medium close shot, Ammar facing left, stern warning, plain wall behind","He leans forward slightly, eyebrows tense, natural blink.",["right","all"]),
 ("@hero @threshold","close shot, hero facing right, skeptical eyes, shadow across jacket","The man reacts with skepticism, slight eyebrow and jaw movement, fixed framing.",["left","all"]),
 ("@ammar @threshold","medium shot, Ammar on right, palm open toward hero, tense expression","Ammar slowly lowers his hand and maintains his gaze. Restrained movement.",["right","all"]),
 ("@hero @threshold","close shot, hero on left, worried eyes, looking right","His eyes widen a little as he looks at the other man, then settles.",["left","all"]),
 ("@threshold","wide view of one open doorway, quiet empty lane beyond, deep shadows","Very slight moving shadow inside the ordinary room, rigid door and wall.",["all"]),
 ("@lane","eye level shot of empty alley, dark sky, a dim lamp, quiet house fronts","Subtle forward drift, shadows stay coherent, no new objects.",["all"]),
 ("@book @family","close insert of one closed leather book lying on a wooden table, warm light","Steady book, slow dust in light, no page turning.",["center","all"]),
 ("@child @family","medium shot, child sitting on the floor beside a table, looking down","Boy looks down and blinks; slight breathing, closed mouth.",["center","all"]),
 ("@book @family","still life, closed book by a lamp on a desk, dark space for credits","Lamp light gently flickers, book stays closed.",["center","all"]),
 ("@family","wide shot, quiet family living room, warm light through window","Curtain moves slightly in breeze, serene empty living room.",["all"]),
]
def outdir(work):return Path(work)/"progress_openfield"
def image_ok(p,sig,width,height):
 try:
  d=json.loads(p.with_suffix(".json").read_text())
  with Image.open(p) as im:
   if im.size!=(width,height):return False
   im.verify()
  return d["signature"]==sig and d["sha256"]==sha(p)
 except (OSError,ValueError,KeyError):return False
def save_image(im,p,sig,meta):
 temp=p.with_suffix(".tmp.png");im.save(temp)
 with Image.open(temp) as ck:ck.verify()
 temp.replace(p);atomic_json(p.with_suffix(".json"),dict(signature=sig,sha256=sha(p),**meta))
def plan(work):
 rows=scene_plan(work)
 for x,(mentions,desc,motion,regions) in zip(rows,SHOT_DESIGN):
  handles=mentions.split()
  x.update(id=x["id"].replace("V2","OF"),mentions=mentions,expected=len(handles),description=desc,motion_prompt=motion,regions=dict(zip([h[1:] for h in handles],regions)),revision=REV)
 return rows
def manifest(work,rows):
 d=outdir(work);d.mkdir(exist_ok=True);refs=d/"elements"
 records=[dict(handle=h,type=typ,displayName=name,description=desc,file=str(refs/(h+".png"))) for h,(typ,name,desc,_) in ELEMENTS.items()]
 src=d/"registry_input.json";dest=d/"shot_manifest.json"
 atomic_json(src,dict(project="khof-s01-v1",elements=records,shots=rows))
 env=dict(os.environ,OPENFIELD_HOME=str(d/"openfield_db"))
 subprocess.run(["node",str(Path(__file__).with_name("openfield_registry.mjs")),str(src),str(dest)],env=env,check=True)
 return json.loads(dest.read_text())["shots"]
def image_ref(p):
 with Image.open(p) as im:return im.convert("RGB")
def region_mask(region):
 m=Image.new("L",(W,H),0);draw=ImageDraw.Draw(m)
 boxes={"left":(0,0,int(W*.58),H),"right":(int(W*.42),0,W,H),"center":(int(W*.19),0,int(W*.81),H),"all":(0,0,W,H)}
 draw.rectangle(boxes[region],fill=255);return m
def adapter_inputs(pipe,processor,width,height,refs,regions,scales):
 """Diffusers 0.36: scalar scale for an unmasked image, per-image scales only with masks."""
 if not refs or not len(refs)==len(regions)==len(scales):
  raise ValueError("IP-Adapter reference/region/scale count mismatch")
 weights=[float(s) for s in scales]
 kwargs={"ip_adapter_image":[refs]}
 if len(refs)==1 and regions[0]=="all":
  # A singleton list in the scale slot reaches list * Tensor in the unmasked processor.
  pipe.set_ip_adapter_scale(weights[0])
 else:
  pipe.set_ip_adapter_scale([weights])
  masks=processor.preprocess([region_mask(r) for r in regions],height=height,width=width)
  kwargs["cross_attention_kwargs"]={"ip_adapter_masks":[masks.reshape(1,len(refs),height,width)]}
 return kwargs

def check_adapter_attention():
 """Execute the real attention processor on tiny CPU tensors, before loading model weights."""
 import torch
 from diffusers.models.attention_processor import Attention, IPAdapterAttnProcessor2_0
 from diffusers.image_processor import IPAdapterMaskProcessor
 from types import SimpleNamespace
 attn=Attention(query_dim=8,cross_attention_dim=8,heads=2,dim_head=4)
 proc=IPAdapterAttnProcessor2_0(hidden_size=8,cross_attention_dim=8,num_tokens=(4,),scale=1.0)
 def set_scale(value):proc.scale=value if isinstance(value,list) else [value]
 pipe=SimpleNamespace(set_ip_adapter_scale=set_scale)
 processor=IPAdapterMaskProcessor()
 for regions,weights in [(["all"],[.63]),(["left","right","all"],[.68,.68,.4]),(["center"],[.58])]:
  n=len(regions);kwargs=adapter_inputs(pipe,processor,64,64,[None]*n,regions,weights)
  with torch.inference_mode():
   result=proc(attn,torch.randn(2,16,8),encoder_hidden_states=(torch.randn(2,6,8),[torch.randn(2,n,4,8)]),**kwargs.get("cross_attention_kwargs",{}))
  if result.shape!=(2,16,8) or not torch.isfinite(result).all():
   raise RuntimeError("IP-Adapter CPU attention preflight failed")
 print("IP-Adapter attention preflight passed (single and regional references)",flush=True)

def element_spec(work,h):
 typ,name,desc,source=ELEMENTS[h]
 src=Path(work)/"source/inputs/EP01_Assets"/(source or "places/S03_Family_TV_Room.png")
 prompt=desc+(", single person, head and shoulders, plain neutral background" if typ=="character" else ", empty scene, no people")+", "+STYLE
 seed=60211+list(ELEMENTS).index(h)*173
 sig=sign(dict(rev=REV,desc=prompt,seed=seed,source=sha(src),adapter=IP_REV))
 return src,prompt,seed,sig,(832,832) if typ=="character" else (W,H)

def element_ready(work,h):
 _,_,_,sig,size=element_spec(work,h)
 return image_ok(outdir(work)/"elements"/(h+".png"),sig,*size)

def board_ready(work,x):
 p=outdir(work)/"boards"/(x["id"]+".png")
 try:
  m=json.loads(p.with_suffix(".json").read_text())
  return m["shot"]==x and image_ok(p,sign(dict(shot=x,prompt=m["prompt"],adapter=IP_REV)),W,H)
 except (OSError,ValueError,KeyError):return False

def memory_status(label):
 # These are actual OS readings, not guesses. SIGKILL alone does not prove OOM.
 data={}
 try:
  for line in Path("/proc/meminfo").read_text().splitlines():
   if line.startswith("MemAvailable:"):data["available_RAM_MiB"]=int(line.split()[1])//1024
  for label2,path in (("cgroup_used","/sys/fs/cgroup/memory.current"),("cgroup_limit","/sys/fs/cgroup/memory.max"),("cgroup_events","/sys/fs/cgroup/memory.events")):
   if Path(path).is_file():data[label2]=Path(path).read_text().strip().replace("\n","; ")
 except OSError:pass
 print("RAM",label,json.dumps(data),flush=True)

def run_image_worker(work,item,ready):
 # The supervisor never imports torch. One image per child releases *all* host
 # and CUDA allocations when that child exits, unlike empty_cache alone.
 if ready():return
 cmd=[sys.executable,"-u",str(Path(__file__).resolve()),"--work",str(work),"--phase","image","--item",item]
 for attempt in range(2):
  memory_status("before "+item)
  result=subprocess.run(cmd)
  memory_status("after "+item)
  if ready():return
  if result.returncode==0:raise RuntimeError("Worker exited without verified checkpoint: "+item)
  if result.returncode==-9 and attempt==0:
   print("SIGKILL: retrying only unfinished image in a clean process:",item,flush=True);time.sleep(3);continue
  if result.returncode==-9:raise RuntimeError("SIGKILL twice: see RAM readings above; saved images are safe. "+item)
  raise subprocess.CalledProcessError(result.returncode,cmd)

def make_boards(work):
 d=outdir(work);d.mkdir(exist_ok=True)
 for sub in ("elements","boards"):(d/sub).mkdir(exist_ok=True)
 rows=plan(work);total=len(ELEMENTS)+len(rows);done=0
 for h,(_,name,_,_) in ELEMENTS.items():
  event("تصميم العنصر "+name)
  run_image_worker(work,"element:"+h,lambda:element_ready(work,h))
  done+=1;progress(done,total,"element @"+h)
 rows=manifest(work,rows)
 for x in rows:
  event("رسم المشهد "+x["id"]+" "+x["mentions"])
  run_image_worker(work,"board:"+x["id"],lambda:board_ready(work,x))
  done+=1;progress(done,total,x["id"])
 checked_shots(work)
 make_review(work,rows)

def render_image(work,item):
 kind,key=item.split(":",1)
 d=outdir(work)
 for sub in ("elements","boards"):(d/sub).mkdir(parents=True,exist_ok=True)
 if kind=="element" and key in ELEMENTS:
  if element_ready(work,key):return
  src,prompt,seed,sig,size=element_spec(work,key)
  typ,name,_,_=ELEMENTS[key]
 elif kind=="board":
  rows=manifest(work,plan(work))
  x=next((row for row in rows if row["id"]==key),None)
  if x is None:raise ValueError("Unknown board: "+key)
  if board_ready(work,x):return
 else:raise ValueError("Unknown image item: "+item)
 import torch,gc
 from huggingface_hub import snapshot_download
 from transformers import CLIPVisionModelWithProjection
 from diffusers import StableDiffusionXLPipeline,EulerAncestralDiscreteScheduler
 from diffusers.image_processor import IPAdapterMaskProcessor
 memory_status("before model load "+item)
 event("فحص IP-Adapter على CPU قبل تحميل الأوزان")
 check_adapter_attention()
 event("تنزيل Animagine + IP-Adapter (مرجع فعلي للصورة)")
 model=snapshot_download(ANIMAGINE,revision=ANIMAGINE_REV,allow_patterns=["model_index.json","scheduler/*","text_encoder/*","text_encoder_2/*","tokenizer/*","tokenizer_2/*","unet/*","vae/*"],max_workers=2)
 ipa=snapshot_download(IP_REPO,revision=IP_REV,allow_patterns=["models/image_encoder/config.json","models/image_encoder/model.safetensors","sdxl_models/"+IP_WEIGHT],max_workers=1)
 enc=CLIPVisionModelWithProjection.from_pretrained(ipa,subfolder="models/image_encoder",torch_dtype=torch.float16,low_cpu_mem_usage=True)
 pipe=StableDiffusionXLPipeline.from_pretrained(model,image_encoder=enc,torch_dtype=torch.float16,use_safetensors=True,add_watermarker=False,low_cpu_mem_usage=True)
 pipe.scheduler=EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)
 pipe.load_ip_adapter(ipa,subfolder="sdxl_models",weight_name=IP_WEIGHT,image_encoder_folder=None)
 pipe.enable_model_cpu_offload();pipe.vae.enable_slicing();pipe.vae.enable_tiling()
 processor=IPAdapterMaskProcessor()
 def generate(prompt,negative,seed,width,height,refs,regions,scales,tag):
  for tok in (pipe.tokenizer,pipe.tokenizer_2):
   for txt in (prompt,negative):
    if len(tok(txt,truncation=False)["input_ids"])>tok.model_max_length:
     raise RuntimeError(tag+" prompt too long")
  kwargs=dict(prompt=prompt,negative_prompt=negative,width=width,height=height,num_inference_steps=28,guidance_scale=5.5,
              generator=torch.Generator("cpu").manual_seed(seed))
  kwargs.update(adapter_inputs(pipe,processor,width,height,refs,regions,scales))
  def step(p,i,t,k):print(tag,"diffusion",i+1,flush=True);return k
  kwargs["callback_on_step_end"]=step
  with torch.inference_mode():return pipe(**kwargs).images[0]
 try:
  if kind=="element":
   p=d/"elements"/(key+".png")
   quarantine(d,p,p.with_suffix(".json"));event("تصميم العنصر "+name)
   ref=image_ref(src)
   if typ=="character":
    w,h0=ref.size;ref=ref.crop((0,0,w,min(h0,w)))
   im=generate(prompt,NEG,seed,*size,[ref],["all"],[.63 if typ=="character" else .23],key)
   save_image(im,p,sig,dict(handle=key,display_name=name,prompt=prompt,visual_status="unreviewed"))
  else:
   rs=x["refs"];desc=", ".join(ELEMENTS[r["handle"]][2] for r in rs if r["role"]=="character")
   room="modest dark Saudi room" if "@threshold" in x["mentions"] else ""
   ptext=", ".join(v for v in (x["description"],desc,room,STYLE) if v)
   if any(len(tok(ptext,truncation=False)["input_ids"])>tok.model_max_length for tok in (pipe.tokenizer,pipe.tokenizer_2)):
    ptext=", ".join(v for v in (x["description"],room,STYLE) if v)
   p=d/"boards"/(x["id"]+".png");sig=sign(dict(shot=x,prompt=ptext,adapter=IP_REV))
   quarantine(d,p,p.with_suffix(".json"));event("رسم المشهد "+x["id"]+" "+x["mentions"])
   refs=[image_ref(r["src"]) for r in rs]
   regions=[x["regions"][r["handle"]] for r in rs]
   scales=[.68 if r["role"]=="character" else .58 if r["role"]=="prop" else .40 for r in rs]
   im=generate(ptext,NEG,x["seed"],W,H,refs,regions,scales,x["id"])
   save_image(im,p,sig,dict(shot=x,prompt=ptext,visual_status="unreviewed"))
  print("CHECKPOINT VERIFIED:",p,flush=True)
  import resource
  print("RESOURCE PEAK",key,"host RSS MiB:",round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024),"GPU allocated MiB:",round(torch.cuda.max_memory_allocated()/2**20),flush=True)
 finally:
  del pipe,enc;gc.collect();torch.cuda.empty_cache()
 # Process exits now. No second image is generated inside this process.

def make_review(work,rows):
 d=outdir(work)
 items=[(d/"elements"/(h+".png"),"@"+h) for h in ELEMENTS]+[(d/"boards"/(x["id"]+".png"),x["id"]+" "+x["mentions"]) for x in rows]
 sheet=Image.new("RGB",(960,((len(items)+2)//3)*202),(15,20,30));draw=ImageDraw.Draw(sheet)
 for i,(p,label) in enumerate(items):
  im=image_ref(p);im.thumbnail((316,176));xx=(i%3)*320;yy=(i//3)*202
  sheet.paste(im,(xx+(320-im.width)//2,yy));draw.text((xx+2,yy+178),label[:44],fill="white")
 sheet.save(d/"OpenField_board_review.jpg",quality=93)
def checked_shots(work):
 d=outdir(work);data=json.loads((d/"shot_manifest.json").read_text());rows=data["shots"]
 expected=plan(work)
 if len(rows)!=len(expected):raise RuntimeError("Shot manifest count")
 for x,y in zip(rows,expected):
  if any(x[k]!=y[k] for k in y):raise RuntimeError("Stale shot manifest")
  for r in x["refs"]:
   if sha(r["src"])!=r["sha256"]:raise RuntimeError("Locked reference changed")
  p=d/"boards"/(x["id"]+".png");m=json.loads(p.with_suffix(".json").read_text())
  if m["shot"]!=x or not image_ok(p,sign(dict(shot=x,prompt=m["prompt"],adapter=IP_REV)),W,H):raise RuntimeError("Unverified board "+x["id"])
 return rows
def motion(work):
 rows=checked_shots(work);d=outdir(work)
 r,base=import_renderer(Path(work)/"source",d)
 event("تحريك اللقطات المعتمدة فقط بعد تحرير نموذج الصور")
 api=r.get_api();stop=threading.Event()
 def tail():
  offset=0
  while not stop.wait(2):
   try:
    with api[3].open("r",errors="replace") as f:f.seek(offset);data=f.read();offset=f.tell()
    for line in data.splitlines()[-8:]:print("LTX:",line[-500:],flush=True)
   except OSError:pass
 thread=threading.Thread(target=tail,daemon=True);thread.start()
 clips=[]
 try:
  for i,x in enumerate(rows):
   event("تحريك "+x["id"]);src=r.BOARD/(x["id"]+".png");p=r.CLIP/(x["id"]+".mp4");meta=p.with_suffix(".json")
   if p.exists() or meta.exists():
    try:
     m=json.loads(meta.read_text());ok=valid_clip(p,x["render_frames"]) and m["sha256"]==sha(p) and m["source_sha256"]==sha(src) and m["seed"]==x["seed"] and m["graph"]["3"]["inputs"]["text"]==x["motion_prompt"]
    except (OSError,ValueError,KeyError):ok=False
    if not ok:quarantine(d,p,meta)
   p=r.render(api,x,src,x["seed"]);cut=r.CUT/(x["id"]+"_silent.mp4")
   trim_silent(p,cut,x["frames"]);clips.append(cut)
   progress(i+1,len(rows),x["id"])
 finally:
  stop.set();thread.join(timeout=4)
  if api[2].poll() is None:api[2].terminate();api[2].wait(timeout=30)
 event("المونتاج حسب تسلسل المشهد والصوت")
 raw=d/"S01_native.mp4";concat_video(clips,raw,2215)
 final=d/"S01_OpenField_92s.mp4";compose_v2(work,raw,final,2215)
 print("VERIFIED technical export, visual QA pending:",final,flush=True)
def main():
 p=argparse.ArgumentParser();p.add_argument("--work",required=True);p.add_argument("--phase",required=True,choices=["plan","boards","motion","image"]);p.add_argument("--item");a=p.parse_args()
 work=Path(a.work).resolve()
 if a.phase=="plan":print(json.dumps(plan(work),ensure_ascii=False,indent=2))
 elif a.phase=="boards":make_boards(work)
 elif a.phase=="image":
  if not a.item:p.error("--phase image requires --item")
  render_image(work,a.item)
 else:motion(work)
if __name__=="__main__":main()
