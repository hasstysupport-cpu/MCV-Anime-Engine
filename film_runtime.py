"""Set up the existing interactive GPU workflow without replacing CUDA PyTorch."""
import argparse, subprocess, sys, tempfile
from pathlib import Path
from setup_runtime import setup, run

COMFY_COMMIT="9d14e3326bcb3e7ada2afbd12ec6d19cd92c9935"
def prepare(env,comfy):
    py=setup(env);comfy=Path(comfy)
    if not comfy.exists():
        print("MCV_STATUS تنزيل محرك ComfyUI",flush=True)
        run(["git","clone","--depth","1","https://github.com/Comfy-Org/ComfyUI.git",comfy])
    current=subprocess.check_output(["git","-C",str(comfy),"rev-parse","HEAD"],text=True).strip()
    if current!=COMFY_COMMIT:
        run(["git","-C",comfy,"fetch","--depth","1","origin",COMFY_COMMIT])
        run(["git","-C",comfy,"checkout","--detach",COMFY_COMMIT])
    marker=comfy/"mcv_requirements_ok"
    if not marker.is_file() or marker.read_text()!=COMFY_COMMIT:
        print("MCV_STATUS تثبيت مكتبات التحريك مع الحفاظ على CUDA",flush=True)
        ver=subprocess.check_output([str(py),"-c","from importlib.metadata import version; print(version('torch')); print(version('torchvision'))"],text=True).splitlines()
        with tempfile.TemporaryDirectory() as tmp:
            constraints=Path(tmp)/"constraints.txt";constraints.write_text(f"torch=={ver[0]}\ntorchvision=={ver[1]}\n")
            run([sys.executable,"-m","pip","--python",py,"install","--progress-bar","on","-c",constraints,
                 "-r",Path(__file__).with_name("requirements.txt"),"-r",comfy/"requirements.txt","gdown>=5,<7"])
        marker.write_text(COMFY_COMMIT)
    # gdown is also needed if a reused marker predates the film setup.
    run([py,"-c","import gdown, torch; from diffusers import StableDiffusionXLImg2ImgPipeline; print('Film runtime imports OK; CUDA:',torch.cuda.is_available())"])

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--env",required=True);p.add_argument("--comfy",required=True);a=p.parse_args();prepare(a.env,a.comfy)
