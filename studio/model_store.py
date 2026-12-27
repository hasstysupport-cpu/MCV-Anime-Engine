"""Story-independent model registry, resource checks and verified downloads."""
import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

GIB = 2**30
MODELS = {'flux_native': ('Comfy-Org/flux2-klein-4B',
                 '5b3abca5c0dc1ecd4eaf3340868d09063fc1c965',
                 'split_files/diffusion_models/flux-2-klein-4b.safetensors',
                 7751105712,
                 'ec3d4e733a771f61c052fb4856c48b336c55eaf2c65487c2a1faeb9bbda7a343'),
 'fluxvae': ('Comfy-Org/flux2-klein-4B',
             '5b3abca5c0dc1ecd4eaf3340868d09063fc1c965',
             'split_files/vae/flux2-vae.safetensors',
             336211292,
             '868fe7b343cc8f3a19dbcfcafbc3d5f888802be3f89bd81b65b3621a066ce8f3'),
 'qwen': ('unsloth/Qwen3-4B-GGUF',
          '22c9fc8a8c7700b76a1789366280a6a5a1ad1120',
          'Qwen3-4B-Q4_K_M.gguf',
          2497281312,
          'f6f851777709861056efcdad3af01da38b31223a3ba26e61a4f8bf3a2195813a'),
 't5': ('city96/umt5-xxl-encoder-gguf',
        'b535255bee98c2b0a59ea7c0ae2dcd0c6657b3b7',
        'umt5-xxl-encoder-Q4_K_M.gguf',
        3655145312,
        '17cf97a5bbbc60a646d6105b832b6f657ce904a8a1ad970e4b59df0c67584a40'),
 'wan4': ('QuantStack/Wan2.2-TI2V-5B-GGUF',
          '57437632ddd08bdcbd1508c866aa22e126ed51d2',
          'Wan2.2-TI2V-5B-Q4_K_M.gguf',
          3433116000,
          '95b19697b7f98e65b0a543640e9ca7b4dfec32e2a6e3731e8e10708be52655e2'),
 'wan5': ('QuantStack/Wan2.2-TI2V-5B-GGUF',
          '57437632ddd08bdcbd1508c866aa22e126ed51d2',
          'Wan2.2-TI2V-5B-Q5_K_M.gguf',
          3810603360,
          '4424633a876511b9be58a41119f7c9d762ea92b3cb74649cdb43cac850e42dba'),
 'wanvae': ('QuantStack/Wan2.2-TI2V-5B-GGUF',
            '57437632ddd08bdcbd1508c866aa22e126ed51d2',
            'VAE/Wan2.2_VAE.safetensors',
            1409400960,
            'e40321bd36b9709991dae2530eb4ac303dd168276980d3e9bc4b6e2b75fed156')}
GROUPS = {"design": ("flux_native","qwen","fluxvae"), "wan4": ("wan4","t5","wanvae"), "wan5": ("wan5","t5","wanvae")}


def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda:stream.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()


def event(message):
    print("MCV_STATUS",message,flush=True)


def progress(done,total,detail):
    print("MCV_PROGRESS "+json.dumps({"done":done,"total":total,"detail":detail},ensure_ascii=False),flush=True)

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
