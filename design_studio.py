"""MCV Studio design-only production: individual drawings, locked identity candidates,
real contact sheets, verified ZIPs. No video generation or paid inference."""
import argparse,hashlib,json,os,sys,subprocess,time,zipfile,shutil
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw,ImageFont
from cinema_openfield import adapter_inputs,check_adapter_attention,memory_status,image_ok,save_image,sha,sign,IP_REPO,IP_REV,IP_WEIGHT,ANIMAGINE,ANIMAGINE_REV
from film_pack import event,progress
from film_pipeline import atomic_json,quarantine
REV="design-studio-v1"
# Production art direction; not claims about the original novel's descriptions.
CAST={
 "HERO":("خوف · شاب","Khawf / young adult","young Saudi Arab man, age 20, messy dark hair, angular jaw, brown eyes, white thobe, black sandals"),
 "CHILD":("خوف · طفل","Khawf / child","Saudi Arab boy age six, messy black hair, brown eyes, short white thobe, black sandals"),
 "CHILD10":("خوف · عشر سنوات","Khawf / age ten","Saudi Arab boy age ten, messy black hair, brown eyes, white thobe, black sandals"),
 "AMMAR":("عمار","Ammar","Arab man, mature face, dark hair and beard, modest period clothing"),
 "CLERIC":("رجل الدين","Cleric","older Arab man, gray beard, traditional modest clothing"),
 "DAJAN":("دجن","Dajan","mysterious Arab man, intense eyes, dark clothing, restrained appearance"),
 "ELDER":("الشيخ","Elder","elderly Arab man, lined face, gray hair, modest traditional clothes"),
 "FATHER":("الأب","Father","middle aged Saudi Arab man, short dark hair, modest traditional clothes"),
 "GUEST1":("الضيف الأول","Guest 1","Arab adult man, short dark hair, everyday period clothing"),
 "GUEST2":("الضيف الثاني","Guest 2","Arab adult man, distinct mature face, everyday period clothing"),
 "GUIDE":("المرشد","Guide","Arab adult guide, alert expression, practical traditional clothes"),
 "HEALER":("المعالج","Healer","Arab older adult, thoughtful eyes, modest traditional clothes"),
 "MOTHER":("الأم","Mother","Saudi Arab mother, warm expressive eyes, modest period clothing and head covering"),
 "SELLER":("البائع","Seller","Arab shopkeeper, mature face, modest period clothing"),
 "SON":("الابن","Son","young Arab boy, dark hair, period clothing"),
 "STUDENT":("الطالب","Student","young Arab student, dark hair, simple period clothing"),
}
STYLE="masterpiece, cinematic hand-drawn 2D anime, crisp ink lines, three-tone cel shading, muted palette"
NEG="3d, CGI, photorealistic, vector icon, collage, multiple people, extra limbs, malformed hands, asymmetrical eyes, watermark, text"
VIEWS={"front":"full body front view, straight relaxed pose, head to toes, neutral ivory background",
 "three_quarter":"full body three quarter view, relaxed standing, head to toes, neutral ivory background",
 "side":"full body strict side profile, relaxed standing, head to toes, neutral ivory background",
 "back":"full body back view, relaxed standing, head to toes, neutral ivory background"}
EXPRESSIONS={"neutral":"calm neutral face","fear":"afraid eyes wide, tense mouth","wonder":"wonder, raised brows, looking up","grief":"sad grief, lowered eyes","defiance":"determined defiant gaze","exhaustion":"exhausted eyes, withdrawn expression"}
HANDS={"open":"one open palm, five fingers","grip":"one closed fist, fingers anatomically bent","point":"one index finger pointing, other fingers folded","book":"two hands holding a closed brown book, five fingers each"}
PANELS=list(VIEWS)+list(EXPRESSIONS)+["hand_"+x for x in HANDS]
PLACES={"threshold":"modest old Saudi room at night, wooden doorway, plaster walls, dim warm lamp",
 "lane":"narrow old Hejaz residential alley, plaster walls, dark blue evening, sparse amber light",
 "family":"modest Hejaz family room, mid-1970s, woven rug, wooden shelves, daylight"}
PROPS={"book":"worn dark leather bound book, closed and open view studies, blank pages", "lamp":"simple old kerosene lamp, aged brass and glass, unlit, neutral background"}

def root(work):return Path(work)/"design_studio"
def source(work,id):
 return Path(work)/"source/inputs/EP01_Assets/cast"/(("CHILD" if id=="CHILD10" else id)+".png")
def base_ref(work,id):
 p=root(work)/"input"/(id+".png")
 return p if p.is_file() else source(work,id)
def panel_path(work,id,key):return root(work)/"panels"/id/(key+".png")
def spec(work,id,key):
 if id in CAST:
  desc=CAST[id][2]
  if key in VIEWS:
   prompt=desc+", "+VIEWS[key]+", "+STYLE
   size=(640,896)
  elif key in EXPRESSIONS:
   prompt=desc+", head and shoulders close-up, "+EXPRESSIONS[key]+", ivory background, "+STYLE
   size=(768,768)
  elif key.startswith("hand_") and key[5:] in HANDS:
   prompt="anatomical anime drawing, "+HANDS[key[5:]]+", matching skin tone and sleeve, ivory background, "+STYLE
   size=(768,768)
  else:raise ValueError(key)
  ref=base_ref(work,id) if key=="front" else panel_path(work,id,"front")
  strength=.61 if key=="front" else (.36 if key.startswith("hand_") else .72)
 elif id=="PLACES" and key in PLACES:
  prompt=PLACES[key]+", environment concept art, no humans, "+STYLE
  size=(1024,576);ref=Path(work)/"source/inputs/EP01_Assets/places/S03_Family_TV_Room.png";strength=.22
 elif id=="PROPS" and key in PROPS:
  prompt=PROPS[key]+", isolated prop, no hands, "+STYLE
  size=(768,768);ref=Path(work)/"source/inputs/EP01_Assets/places/S03_Family_TV_Room.png";strength=.15
 else:raise ValueError((id,key))
 seed=int(hashlib.sha256((id+":"+key).encode()).hexdigest()[:8],16)%2**31
 sig=sign(dict(revision=REV,id=id,key=key,prompt=prompt,seed=seed,size=size,reference=sha(ref),adapter=IP_REV))
 return prompt,ref,strength,size,seed,sig
def ready(work,id,key):
 try:
  *_,size,seed,sig=spec(work,id,key)
  return image_ok(panel_path(work,id,key),sig,*size)
 except OSError:return False

def generate(work,id,key):
 if ready(work,id,key):return
 prompt,ref,strength,size,seed,sig=spec(work,id,key)
 import torch,gc
 from diffusers import StableDiffusionXLPipeline,EulerAncestralDiscreteScheduler
 from diffusers.image_processor import IPAdapterMaskProcessor
 from transformers import CLIPVisionModelWithProjection
 from huggingface_hub import snapshot_download
 check_adapter_attention()
 event("تحميل محرك التصميم من الكاش")
 model=snapshot_download(ANIMAGINE,revision=ANIMAGINE_REV,allow_patterns=["model_index.json","scheduler/*","text_encoder/*","text_encoder_2/*","tokenizer/*","tokenizer_2/*","unet/*","vae/*"],max_workers=2)
 ipa=snapshot_download(IP_REPO,revision=IP_REV,allow_patterns=["models/image_encoder/config.json","models/image_encoder/model.safetensors","sdxl_models/"+IP_WEIGHT],max_workers=1)
 enc=CLIPVisionModelWithProjection.from_pretrained(ipa,subfolder="models/image_encoder",torch_dtype=torch.float16,low_cpu_mem_usage=True)
 pipe=StableDiffusionXLPipeline.from_pretrained(model,image_encoder=enc,torch_dtype=torch.float16,use_safetensors=True,add_watermarker=False,low_cpu_mem_usage=True)
 pipe.scheduler=EulerAncestralDiscreteScheduler.from_config(pipe.scheduler.config)
 pipe.load_ip_adapter(ipa,subfolder="sdxl_models",weight_name=IP_WEIGHT,image_encoder_folder=None)
 pipe.enable_model_cpu_offload();pipe.vae.enable_slicing();pipe.vae.enable_tiling()
 for tok in (pipe.tokenizer,pipe.tokenizer_2):
  if max(len(tok(v,truncation=False)["input_ids"]) for v in (prompt,NEG))>tok.model_max_length:raise RuntimeError("Prompt exceeds CLIP token budget: "+id+"/"+key)
 with Image.open(ref) as im:reference=im.convert("RGB")
 if key in EXPRESSIONS:
  # Use the upper part of the locked full-body image: never pass an entire sheet.
  w,h=reference.size;reference=reference.crop((int(w*.18),0,int(w*.82),int(h*.37)))
 kw=adapter_inputs(pipe,IPAdapterMaskProcessor(),*size,[reference],["all"],[strength])
 def step(p,i,t,k):print(id,key,"diffusion",i+1,"/28",flush=True);return k
 event("رسم "+id+" / "+key)
 with torch.inference_mode():
  result=pipe(prompt=prompt,negative_prompt=NEG,width=size[0],height=size[1],num_inference_steps=28,guidance_scale=5.5,
    generator=torch.Generator("cpu").manual_seed(seed),callback_on_step_end=step,**kw).images[0]
 p=panel_path(work,id,key);p.parent.mkdir(parents=True,exist_ok=True)
 quarantine(root(work),p,p.with_suffix(".json"))
 save_image(result,p,sig,dict(id=id,panel=key,prompt=prompt,reference_sha256=sha(ref),approval="UNREVIEWED"))
 print("VERIFIED IMAGE:",p,flush=True)
 del pipe,enc;gc.collect();torch.cuda.empty_cache()

def worker(work,id,key):
 if ready(work,id,key):return
 cmd=[sys.executable,"-u",str(Path(__file__).resolve()),"panel","--work",str(work),"--id",id,"--panel",key]
 for attempt in range(2):
  memory_status("before "+id+"/"+key)
  r=subprocess.run(cmd)
  memory_status("after "+id+"/"+key)
  if ready(work,id,key):return
  if r.returncode==-9 and attempt==0:time.sleep(3);continue
  raise RuntimeError("Unfinished image "+id+"/"+key+"; exit "+str(r.returncode)+"; checkpoints retained")
def pick_font(size,bold=False):
 paths=["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
 for p in paths:
  if Path(p).exists():return ImageFont.truetype(p,size)
 return ImageFont.load_default()
def sheet(work,id):
 # Layout is assembled from actual independently rendered panels, not a generated collage.
 w,h=1600,2390;im=Image.new("RGB",(w,h),"#f7f4ed");d=ImageDraw.Draw(im)
 title=CAST[id][1];d.text((65,55),title,font=pick_font(60,True),fill="#21242c")
 d.text((1530,53),CAST[id][0],anchor="ra",font=pick_font(45,True),fill="#21242c")
 d.text((70,143),"MCV STUDIO / CHARACTER MODEL SHEET   •   UNREVIEWED",font=pick_font(25,True),fill="#9a493c")
 # Palette extracted directly from the front candidate (not a fabricated specification).
 with Image.open(panel_path(work,id,"front")) as canonical:
  quant=canonical.convert("RGB").resize((100,140)).quantize(colors=12)
  palette=quant.getpalette();colors=[]
  for _,idx in sorted(quant.getcolors(),reverse=True):
   rgb=tuple(palette[idx*3:idx*3+3])
   if max(rgb)-min(rgb)>15 or max(rgb)<170: colors.append(rgb)
   if len(colors)==5:break
  for j,rgb in enumerate(colors):
   x=1140+j*70;d.rounded_rectangle((x,123,x+52,175),7,fill=rgb,outline="#c5bfb4",width=1)
 d.line((65,194,w-65,194),fill="#9a493c",width=3)
 def row(keys,y,heights,label):
  d.text((65,y),label,font=pick_font(30,True),fill="#23232a")
  tile=(w-130)//len(keys);top=y+55
  for i,k in enumerate(keys):
   with Image.open(panel_path(work,id,k)) as picture:
    pic=ImageOps.contain(picture.convert("RGB"),(tile-18,heights))
   x=65+i*tile;im.paste(pic,(x+(tile-pic.width)//2,top+(heights-pic.height)//2))
   d.text((x+10,top+heights+10),k.replace("_"," ").upper(),font=pick_font(18,True),fill="#5c4c45")
 row(list(VIEWS),225,690,"01  /  TURNAROUNDS")
 row(list(EXPRESSIONS)[:3],1040,355,"02  /  EXPRESSION STUDIES")
 row(list(EXPRESSIONS)[3:],1500,300,"03  /  EXPRESSION STUDIES")
 row(["hand_"+x for x in HANDS],1900,300,"04  /  HANDS & PROPS")
 d.text((65,2320),"Identity must be visually approved before animation.  •  MCV Studio",font=pick_font(25),fill="#9a493c")
 dest=root(work)/"sheets"/(id+".png");dest.parent.mkdir(parents=True,exist_ok=True)
 tmp=dest.with_suffix(".tmp.png");im.save(tmp);tmp.replace(dest);return dest

def select(ids):
 ids=list(CAST) if ids=="all" else ids.split(",")
 if not ids or len(ids)!=len(set(ids)) or any(x not in CAST for x in ids):raise ValueError("Choose distinct named cast IDs")
 return ids
def render(work,ids,extras=False):
 tasks=[(i,k) for i in ids for k in PANELS]
 if extras:tasks += [("PLACES",k) for k in PLACES]+[("PROPS",k) for k in PROPS]
 for i,(id,key) in enumerate(tasks):
  event("تصميم "+id+" / "+key)
  worker(work,id,key);progress(i+1,len(tasks),id+"/"+key)
  if id in CAST and key==PANELS[-1]:sheet(work,id)
 return tasks
def package(work,ids,extras,archive):
 tasks=[(i,k) for i in ids for k in PANELS]
 if extras:tasks += [("PLACES",k) for k in PLACES]+[("PROPS",k) for k in PROPS]
 d=root(work);paths=[]
 for i,k in tasks:
  if not ready(work,i,k):raise RuntimeError("Unverified panel "+i+"/"+k)
  p=panel_path(work,i,k);paths.extend([p,p.with_suffix(".json")])
 for i in ids:paths.append(sheet(work,i))
 manifest={"revision":REV,"approval":"UNREVIEWED","cast":[{"id":i,"name":CAST[i][0],"design":CAST[i][2],"canonical":"panels/"+i+"/front.png"} for i in ids],"files":{str(p.relative_to(d)):sha(p) for p in paths}}
 m=d/"manifest.json";atomic_json(m,manifest);paths.append(m)
 archive=Path(archive);archive.parent.mkdir(parents=True,exist_ok=True);temp=archive.with_suffix(".tmp.zip")
 with zipfile.ZipFile(temp,"w",zipfile.ZIP_DEFLATED) as z:
  for p in paths:z.write(p,p.relative_to(d))
 with zipfile.ZipFile(temp) as z:
  if z.testzip() is not None:raise RuntimeError("Corrupt ZIP")
  for name,digest in manifest["files"].items():
   if hashlib.sha256(z.read(name)).hexdigest()!=digest:raise RuntimeError("ZIP hash mismatch "+name)
 temp.replace(archive);print("VERIFIED DESIGN PACK:",archive,flush=True)
def import_sheet(work,id,path,box):
 # Explicit normalized crop of one character, never send the full collage to IP-Adapter.
 if id not in CAST or len(box)!=4 or not (0<=box[0]<box[2]<=1 and 0<=box[1]<box[3]<=1):raise ValueError("Invalid crop")
 with Image.open(path) as im:
  w,h=im.size;ref=im.convert("RGB").crop(tuple(round(v*(w if i%2==0 else h)) for i,v in enumerate(box)))
 if min(ref.size)<64:raise ValueError("Crop too small")
 dest=root(work)/"input"/(id+".png");dest.parent.mkdir(parents=True,exist_ok=True);ref.save(dest)
 print("Imported individual reference:",dest,flush=True)
def main():
 p=argparse.ArgumentParser();p.add_argument("action",choices=["render","panel","package","import"])
 p.add_argument("--work",required=True);p.add_argument("--cast",default="HERO");p.add_argument("--extras",action="store_true")
 p.add_argument("--id");p.add_argument("--panel");p.add_argument("--archive");p.add_argument("--sheet");p.add_argument("--box",nargs=4,type=float)
 a=p.parse_args();work=Path(a.work)
 if a.action=="panel":generate(work,a.id,a.panel)
 elif a.action=="import":import_sheet(work,a.id,a.sheet,a.box)
 elif a.action=="render":render(work,select(a.cast),a.extras)
 elif a.action=="package":package(work,select(a.cast),a.extras,a.archive)
if __name__=="__main__":main()
