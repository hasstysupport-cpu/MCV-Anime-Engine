"""Download only the files required by the staged local LTX pipeline."""
import argparse
import json
from pathlib import Path
from engine import MODEL_ID

COMPONENTS = {"text_encoder", "tokenizer", "transformer", "vae", "scheduler"}


def required_file(name):
    parts = name.split("/")
    return (name == "model_index.json" or
            (len(parts) == 2 and parts[0] in COMPONENTS
             and Path(name).suffix in {".json", ".safetensors", ".model", ".txt", ".spm"}))


def download(model_id, output):
    from huggingface_hub import HfApi, hf_hub_download
    print("MCV_STATUS فحص ملفات الموديل من Hugging Face", flush=True)
    info = HfApi().model_info(model_id, files_metadata=True)
    files = [f for f in info.siblings if required_file(f.rfilename)]
    if not files or any(f.size is None for f in files):
        raise RuntimeError("Model file sizes unavailable; cannot verify download.")
    names = {f.rfilename for f in files}
    expected = {"model_index.json", "text_encoder/config.json", "transformer/config.json",
                "vae/config.json", "scheduler/scheduler_config.json", "tokenizer/tokenizer_config.json"}
    if not expected <= names or not all(any(n.startswith(part+"/") and n.endswith(".safetensors")
                   for n in names) for part in ("text_encoder","transformer","vae")):
        raise RuntimeError("Model repository does not contain the required LTX components.")
    files.sort(key=lambda f: (f.rfilename != "model_index.json", f.rfilename))
    total = sum(f.size for f in files)
    done = 0
    root = None
    print("MCV_STATUS تنزيل الأوزان (النسبة من الملفات المكتملة فعلاً)", flush=True)
    for i, file in enumerate(files, 1):
        print(f"File {i}/{len(files)}: {file.rfilename} ({file.size/2**20:.1f} MiB)", flush=True)
        path = Path(hf_hub_download(model_id, file.rfilename, revision=info.sha))
        if path.stat().st_size != file.size:
            raise RuntimeError(f"Downloaded size mismatch: {file.rfilename}")
        if file.rfilename == "model_index.json":
            root = path.parent
        done += file.size
        print("MCV_PROGRESS " + json.dumps({"done":done,"total":total,
              "detail":f"{done/2**30:.2f} / {total/2**30:.2f} GiB · {i}/{len(files)} files"}), flush=True)
    if root is None:
        raise RuntimeError("Model snapshot is missing.")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(str(root), encoding="utf-8")
    print("Model snapshot ready:", root, flush=True)
    return root


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", default=MODEL_ID)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    download(args.model, args.output)
