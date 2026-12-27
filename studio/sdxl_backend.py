"""Optional isolated SDXL/Animagine image worker (experimental GPU profile)."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from studio import project as p
from tools import shotpack

MODELS={
    "animagine-xl":("cagliostrolab/animagine-xl-4.0","2b7c1b397761bf5bd3cc42e5b39ec99314a75a96",None),
    "sdxl-base":("stabilityai/stable-diffusion-xl-base-1.0","462165984030d82259a11f4367a4eed129e94a7b","fp16"),
}
IPA_REPO="h94/IP-Adapter"
IPA_REV="018e402774aeeddd60609b4ecdb7e298259dc729"
IPA_WEIGHT="ip-adapter-plus_sdxl_vit-h.safetensors"
NEG="bad anatomy, deformed hands, extra limbs, text, watermark, blurry"
REV="sdxl-worker-v1"


class ImageWorker:
    """One worker process per image avoids accumulating offload hooks."""
    def __init__(self,model,cache,config):
        self.model,self.cache,self.config=model,Path(cache),config
    def render_image(self,unused,dest,prompt,refs,size,seed):
        if len(refs)>1:
            raise ValueError("SDXL IP-Adapter supports one reference here. Choose FLUX for two references or import a composed board.")
        dest.parent.mkdir(parents=True,exist_ok=True)
        req={"model":self.model,"prompt":prompt,"reference":str(refs[0].resolve()) if refs else None,"size":list(size),"seed":seed,
             "negative":self.config.get("image_negative_prompt",NEG),"steps":self.config.get("image_steps",28),"cache":str(self.cache.resolve()),"output":str(dest.resolve())}
        signature=p.fingerprint([REV,MODELS[self.model],IPA_REV,req,[shotpack.digest(x) for x in refs]])
        try:
            if p.read(dest.with_suffix(".json"))=={"signature":signature,"sha256":shotpack.digest(dest)}:
                from PIL import Image
                with Image.open(dest) as im: im.verify()
                print("Verified image checkpoint",dest.name,flush=True);return
        except (OSError,ValueError):pass
        with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
            spec=Path(temp)/"request.json";spec.write_text(json.dumps(req))
            subprocess.run([sys.executable,"-u","-m","studio.sdxl_backend",str(spec)],check=True)
        shotpack.atomic_json(dest.with_suffix(".json"),{"signature":signature,"sha256":shotpack.digest(dest)})


def worker(spec):
    import torch
    from PIL import Image
    from huggingface_hub import snapshot_download
    from diffusers import StableDiffusionXLPipeline,EulerAncestralDiscreteScheduler
    from transformers import CLIPVisionModelWithProjection
    model,rev,variant=MODELS[spec["model"]]
    cache=Path(spec["cache"]);cache.mkdir(parents=True,exist_ok=True)
    p.required_gpu(cache,spec["model"])
    os.environ.setdefault("HF_HUB_DISABLE_XET","1")
    # Only diffusers component files, not the duplicated single-file checkpoints.
    patterns=["model_index.json","scheduler/*","tokenizer/*","tokenizer_2/*"]
    for component,base in (("text_encoder","model"),("text_encoder_2","model"),("unet","diffusion_pytorch_model"),("vae","diffusion_pytorch_model")):
        patterns.extend([component+"/config.json", component+"/"+base+(".fp16" if variant else "")+".safetensors"])
    print("MCV_STATUS Downloading pinned SDXL components",flush=True)
    existing=cache/"hf"/("models--"+model.replace("/","--"))/"snapshots"/rev
    if not existing.is_dir() and p.resource_report(cache)["disk_free_gib"]<p.CATALOG[spec["model"]]["disk_gib"]:
        raise RuntimeError("Insufficient disk for uncached image model and reference adapter")
    path=snapshot_download(model,revision=rev,allow_patterns=patterns,cache_dir=cache/"hf",max_workers=1)
    kwargs={"torch_dtype":torch.float16,"use_safetensors":True,"add_watermarker":False,"low_cpu_mem_usage":True}
    if variant:kwargs["variant"]=variant
    if spec["reference"]:
        ipa=snapshot_download(IPA_REPO,revision=IPA_REV,allow_patterns=["models/image_encoder/config.json","models/image_encoder/model.safetensors","sdxl_models/"+IPA_WEIGHT],cache_dir=cache/"hf",max_workers=1)
        kwargs["image_encoder"]=CLIPVisionModelWithProjection.from_pretrained(ipa,subfolder="models/image_encoder",torch_dtype=torch.float16,low_cpu_mem_usage=True)
    pipeline=StableDiffusionXLPipeline.from_pretrained(path,**kwargs)
    pipeline.scheduler=EulerAncestralDiscreteScheduler.from_config(pipeline.scheduler.config)
    generation={"prompt":spec["prompt"],"negative_prompt":spec["negative"],"width":spec["size"][0],"height":spec["size"][1],"num_inference_steps":spec["steps"],"guidance_scale":5.5,"generator":torch.Generator("cpu").manual_seed(spec["seed"])}
    if spec["reference"]:
        pipeline.load_ip_adapter(ipa,subfolder="sdxl_models",weight_name=IPA_WEIGHT,image_encoder_folder=None)
        pipeline.set_ip_adapter_scale(0.55)
        with Image.open(spec["reference"]) as im: generation["ip_adapter_image"]=im.convert("RGB").copy()
    for tokenizer in (pipeline.tokenizer,pipeline.tokenizer_2):
        for text in (spec["prompt"],spec["negative"]):
            if len(tokenizer(text,truncation=False)["input_ids"])>tokenizer.model_max_length:
                raise ValueError("SDXL prompt exceeds tokenizer capacity; shorten style/shot descriptions instead of silently truncating.")
    pipeline.enable_model_cpu_offload()
    pipeline.vae.enable_tiling()
    pipeline.vae.enable_slicing()
    def step(_,i,_t,k):
        p.progress(i+1,spec["steps"],"diffusion");return k
    generation["callback_on_step_end"]=step
    print("MCV_STATUS SDXL diffusion",flush=True)
    with torch.inference_mode():image=pipeline(**generation).images[0]
    dest=Path(spec["output"]);tmp=dest.with_suffix(".tmp.png")
    if image.size!=tuple(spec["size"]):raise RuntimeError("Unexpected generated image dimensions")
    image.save(tmp)
    with Image.open(tmp) as im:im.verify()
    tmp.replace(dest)
    print("Verified image:",dest,flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("request",type=Path)
    worker(p.read(parser.parse_args().request))
