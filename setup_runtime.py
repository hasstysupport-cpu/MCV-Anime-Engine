"""Prepare isolated dependencies while retaining the host's CUDA-enabled PyTorch."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def run(args):
    print("+", " ".join(map(str, args[:4])), flush=True)
    subprocess.run([str(a) for a in args], check=True)


def setup(envdir):
    repo = Path(__file__).resolve().parent
    envdir = Path(envdir).expanduser().resolve()
    py = envdir / "bin" / "python"
    if not py.is_file():
        print("MCV_STATUS إعداد بيئة Python", flush=True)
        try:
            # --without-pip avoids ensurepip failure on Colab's Debian Python.
            run([sys.executable, "-m", "venv", "--without-pip", "--system-site-packages", envdir])
        except subprocess.CalledProcessError:
            # virtualenv is installed into a temporary directory, not global site-packages.
            with tempfile.TemporaryDirectory(prefix="mcv-virtualenv-") as helper:
                run([sys.executable, "-m", "pip", "install", "--target", helper, "virtualenv>=20,<21"])
                cmd = [sys.executable, "-m", "virtualenv", "--system-site-packages", str(envdir)]
                env = dict(os.environ, PYTHONPATH=helper)
                subprocess.run(cmd, env=env, check=True)
    # A venv without ensurepip still works: host pip manages the target interpreter.
    # Never modify or reinstall host PyTorch (requirements intentionally omit torch).
    try:
        torch_version = subprocess.check_output(
            [str(py), "-c", "from importlib.metadata import version; print(version('torch'))"],
            text=True).strip()
    except subprocess.CalledProcessError as exc:
        raise RuntimeError("Install CUDA-enabled PyTorch in the host environment first.") from exc
    print("MCV_STATUS تثبيت المكتبات المطلوبة", flush=True)
    with tempfile.TemporaryDirectory(prefix="mcv-constraints-") as folder:
        constraints = Path(folder) / "constraints.txt"
        constraints.write_text(f"torch=={torch_version}\n")
        run([sys.executable, "-m", "pip", "--python", py, "install",
             "--progress-bar", "on", "-c", constraints, "-r", repo / "requirements.txt"])
    print("MCV_STATUS اختبار استيراد المكتبات وCUDA", flush=True)
    run([py, "-c", "import torch; print('PyTorch:', torch.__version__, 'CUDA:', torch.cuda.is_available()); from diffusers import LTXPipeline, LTXVideoTransformer3DModel, AutoencoderKLLTXVideo; from transformers import T5EncoderModel; import telegram; print('Imports OK')"])
    return py


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", default="/content/mcv-venv")
    args = parser.parse_args()
    print("Runtime Python:", setup(args.env), flush=True)
