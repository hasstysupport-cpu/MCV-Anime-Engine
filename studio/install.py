"""Install only the selected, pinned local workflow in an isolated environment."""
import importlib.metadata
import os
import subprocess
import sys
from pathlib import Path
from studio.project import resource_report

COMFY_URL="https://github.com/Comfy-Org/ComfyUI.git"
COMFY_REV="42fcf290e59d10fc02f0ffeda9a2be8232402b88"
GGUF_URL="https://github.com/city96/ComfyUI-GGUF.git"
GGUF_REV="6ea2651e7df66d7585f6ffee804b20e92fb38b8a"

def run(*args):
    subprocess.run([str(a) for a in args],check=True)

def checkout(url,rev,folder):
    if not folder.exists():
        folder.parent.mkdir(parents=True,exist_ok=True)
        run("git","clone","--no-checkout","--filter=blob:none",url,folder)
    actual=subprocess.check_output(["git","-C",str(folder),"remote","get-url","origin"],text=True).strip()
    if actual!=url: raise RuntimeError("Unexpected runtime repo")
    current=subprocess.check_output(["git","-C",str(folder),"rev-parse","HEAD"],text=True).strip()
    if current!=rev:
        run("git","-C",folder,"fetch","--depth","1","origin",rev)
        run("git","-C",folder,"checkout","--detach",rev)

def install(root):
    root=root.resolve()
    root.mkdir(parents=True,exist_ok=True)
    info=resource_report(root)
    if not info["gpu"] or info.get("vram_free_gib",0)<10 or info.get("ram_free_gib",0)<5 or info["disk_free_gib"]<15:
        raise RuntimeError("Local backend needs an available compatible GPU, RAM and disk; no install started")
    print("MCV_STATUS Preparing pinned runtime",flush=True)
    env=root/"venv"; py=env/"bin/python"; comfy=root/"ComfyUI"
    if not py.exists():
        run(sys.executable,"-m","venv","--system-site-packages","--without-pip",env)
    checkout(COMFY_URL,COMFY_REV,comfy)
    checkout(GGUF_URL,GGUF_REV,comfy/"custom_nodes/ComfyUI-GGUF")
    constraints=root/"constraints.txt"
    pins=[]
    for name in ("torch","torchvision","torchaudio"):
        try: pins.append(name+"=="+importlib.metadata.version(name))
        except importlib.metadata.PackageNotFoundError: pass
    if not any(x.startswith("torch==") for x in pins):
        raise RuntimeError("CUDA PyTorch must come from the authorized host runtime")
    pins.append("sentencepiece==0.2.1")
    constraints.write_text("\n".join(pins)+"\n")
    smoke="import torch, requests, PIL, sentencepiece, google.protobuf, huggingface_hub; from sentencepiece import sentencepiece_model_pb2; assert torch.cuda.is_available(); assert sentencepiece.__version__=='0.2.1'; print('CUDA and SentencePiece verified',torch.__version__,torch.cuda.get_device_name(0),google.protobuf.__version__)"
    stamp=root/"ready.txt"; signature="\n".join(pins+[COMFY_REV,GGUF_REV])
    if not stamp.exists() or stamp.read_text()!=signature or subprocess.run([str(py),"-c",smoke]).returncode:
        print("MCV_STATUS Installing isolated dependencies",flush=True)
        run(sys.executable,"-m","pip","--python",py,"install","--prefer-binary","--progress-bar","on","-c",constraints,"-r",comfy/"requirements.txt","-r",comfy/"custom_nodes/ComfyUI-GGUF/requirements.txt","huggingface_hub>=0.34,<2","sentencepiece==0.2.1")
        run(py,"-c",smoke)
        stamp.write_text(signature)
    print("Runtime ready:",py,comfy,flush=True)
    return py,comfy

def install_sdxl(root):
    root=root.resolve();root.mkdir(parents=True,exist_ok=True)
    info=resource_report(root)
    if not info["gpu"] or info.get("vram_free_gib",0)<10 or info.get("ram_free_gib",0)<6 or info["disk_free_gib"]<15:
        raise RuntimeError("SDXL requires compatible authorized GPU, RAM and storage")
    env=root/"venv-sdxl";py=env/"bin/python"
    if not py.exists():run(sys.executable,"-m","venv","--system-site-packages","--without-pip",env)
    pins=[]
    for name in ("torch","torchvision","torchaudio"):
        try:pins.append(name+"=="+importlib.metadata.version(name))
        except importlib.metadata.PackageNotFoundError:pass
    if not any(x.startswith("torch==") for x in pins):raise RuntimeError("Host CUDA torch missing")
    constraints=root/"sdxl-constraints.txt";constraints.write_text("\n".join(pins)+"\n")
    requirements=Path(__file__).resolve().parents[1]/"requirements-sdxl.txt"
    smoke="import torch, diffusers, transformers, sentencepiece; from sentencepiece import sentencepiece_model_pb2; from diffusers import StableDiffusionXLPipeline; assert torch.cuda.is_available(); assert diffusers.__version__=='0.36.0' and transformers.__version__=='4.57.3'; print('SDXL imports and CUDA verified')"
    import hashlib
    stamp=root/"sdxl-ready.txt";signature=hashlib.sha256((requirements.read_text()+str(pins)).encode()).hexdigest()
    if not stamp.exists() or stamp.read_text()!=signature or subprocess.run([str(py),"-c",smoke]).returncode:
        run(sys.executable,"-m","pip","--python",py,"install","--prefer-binary","-c",constraints,"-r",requirements)
        run(py,"-c",smoke);stamp.write_text(signature)

def install_planner(root):
    root=root.resolve();root.mkdir(parents=True,exist_ok=True)
    info=resource_report(root)
    if info.get("ram_free_gib",0)<7 or info["disk_free_gib"]<5:raise RuntimeError("Insufficient planner RAM/disk")
    env=root/"venv-planner";py=env/"bin/python"
    if not py.exists():run(sys.executable,"-m","venv","--system-site-packages","--without-pip",env)
    pins=root/"planner-constraints.txt"
    pins.write_text("torch=="+importlib.metadata.version("torch")+"\n")
    requirements=Path(__file__).resolve().parents[1]/"requirements-planner.txt"
    smoke="import torch, transformers; from transformers import AutoModelForCausalLM, AutoTokenizer; assert transformers.__version__=='4.57.3'; print('Planner imports verified')"
    if subprocess.run([str(py),"-c",smoke]).returncode:
        run(sys.executable,"-m","pip","--python",py,"install","--prefer-binary","-c",pins,"-r",requirements)
        run(py,"-c",smoke)

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--profile",choices=["comfy","sdxl","planner"],default="comfy")
    args=parser.parse_args()
    {"comfy":install,"sdxl":install_sdxl,"planner":install_planner}[args.profile](args.root)
