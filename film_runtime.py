"""Set up the existing interactive GPU workflow without replacing CUDA PyTorch."""
import argparse, hashlib, json, subprocess, sys, tempfile
from pathlib import Path
from setup_runtime import setup, run

COMFY_COMMIT="9d14e3326bcb3e7ada2afbd12ec6d19cd92c9935"
def prepare(env,comfy,stage="motion"):
    py=setup(env)
    if stage=="boards":
        run([py,"-c","import torch; from diffusers import StableDiffusionXLPipeline, StableDiffusionXLImg2ImgPipeline; assert torch.cuda.is_available(); print('Board runtime ready')"])
        return
    comfy=Path(comfy)
    if not comfy.exists():
        print("MCV_STATUS تنزيل محرك ComfyUI",flush=True)
        run(["git","clone","--depth","1","https://github.com/Comfy-Org/ComfyUI.git",comfy])
    current=subprocess.check_output(["git","-C",str(comfy),"rev-parse","HEAD"],text=True).strip()
    if current!=COMFY_COMMIT:
        run(["git","-C",comfy,"fetch","--depth","1","origin",COMFY_COMMIT])
        run(["git","-C",comfy,"checkout","--detach",COMFY_COMMIT])
    marker=comfy/"mcv_requirements_ok"
    try:
        ver=subprocess.check_output([str(py),"-c","from importlib.metadata import version; print(version('torch')); print(version('torchvision'))"],text=True).splitlines()
    except subprocess.CalledProcessError as exc:
        raise RuntimeError("Colab must supply compatible CUDA torch and torchvision before installing ComfyUI.") from exc
    req=Path(__file__).with_name("requirements.txt")
    stamp=json.dumps(dict(commit=COMFY_COMMIT,python=str(py),torch=ver[0],torchvision=ver[1],
                    req_sha=hashlib.sha256(req.read_bytes()).hexdigest()),sort_keys=True)
    smoke=[py,"-c","import torch, torchvision, aiohttp, requests, safetensors; from diffusers import StableDiffusionXLPipeline, StableDiffusionXLImg2ImgPipeline; assert torch.cuda.is_available(), 'CUDA GPU unavailable'; print('Film runtime imports OK; CUDA:',torch.cuda.is_available())"]
    if marker.is_file() and marker.read_text()==stamp:
        if subprocess.run([str(v) for v in smoke]).returncode==0:return
    print("MCV_STATUS تثبيت مكتبات التحريك مع الحفاظ على CUDA",flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        constraints=Path(tmp)/"constraints.txt";constraints.write_text(f"torch=={ver[0]}\ntorchvision=={ver[1]}\n")
        run([sys.executable,"-m","pip","--python",py,"install","--progress-bar","on","--retries","5","--timeout","60","-c",constraints,
             "-r",req,"-r",comfy/"requirements.txt"])
    run(smoke)
    marker.write_text(stamp)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--env",required=True);p.add_argument("--comfy",required=True);p.add_argument("--stage",choices=["boards","motion"],default="motion");a=p.parse_args();prepare(a.env,a.comfy,a.stage)
