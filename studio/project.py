"""Film-independent, declarative project compiler and review gates."""
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from tools import shotpack
from studio.styles import STYLES

ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
CATALOG = {
    "qwen-planner": {"role":"text","local":True,"disk_gib":5,"ram_free_gib":7,"note":"Optional Qwen2.5 1.5B local text pilot; CPU or authorized GPU; draft only."},
    "flux-klein": {"role": "image", "local": True, "disk_gib": 11, "vram_free_gib": 10, "ram_free_gib": 5, "note": "FLUX.2 Klein 4B native + GGUF text; 4 steps; reference images supported; experimental."},
    "animagine-xl": {"role":"image","local":True,"disk_gib":15,"vram_free_gib":10,"ram_free_gib":6,"references":1,"note":"Animagine XL 4.0 anime-specialized SDXL; experimental single-reference IP-Adapter."},
    "sdxl-base": {"role":"image","local":True,"disk_gib":12,"vram_free_gib":10,"ram_free_gib":6,"references":1,"note":"SDXL base general illustration and stylization; experimental single-reference IP-Adapter."},
    "import": {"role": "image", "local": False, "note": "User/agent supplies PNG/JPEG reference and boards; no model download."},
    "wan4": {"role": "video", "local": True, "disk_gib": 9, "vram_free_gib": 10, "ram_free_gib": 5, "note": "Wan 2.2 5B Q4_K_M; 576x320, 16 fps native; earlier pilot ran on T4; review required."},
    "wan5": {"role": "video", "local": True, "disk_gib": 9, "vram_free_gib": 10, "ram_free_gib": 5, "note": "Wan 2.2 5B Q5_K_M; experimental, same-seed comparison."},
    "hf-a14b": {"role": "video", "local": False, "url": "https://huggingface.co/spaces/mmmbfr/MCV-Anime-Engine", "note": "Hosted manual shot handoff, Wan A14B. Requires actual authorized quota; do not automate quota bypass."},
    "external": {"role": "video", "local": False, "note": "Import a reviewed clip from a user-authorized renderer. No implicit API calls."},
}
VIEWS = {
    "front": "full body front view, neutral stance",
    "three_quarter": "full body three quarter view, same identity",
    "side": "full body side profile, same silhouette",
    "back": "full body rear view, same outfit",
    "neutral": "head portrait, neutral expression",
    "joy": "head portrait, joyful expression",
    "fear": "head portrait, fearful expression",
    "sad": "head portrait, sad expression",
    "anger": "head portrait, angry expression",
    "wonder": "head portrait, curious expression",
    "hands_open": "close up of open hand, correct finger anatomy and sleeve",
    "hands_grip": "close up of hand holding a neutral prop, correct finger anatomy",
    "hands_point": "close up of one pointing hand, accurate fingers and wrist",
    "hands_book": "close up of both hands holding an open book, coherent anatomy and sleeves",
}
NEGATIVE = "warped anatomy, unwanted camera cuts, new characters, face drift, morphing, temporal flicker, text, watermark"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def string(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(label + " must be nonempty text")
    return value


def valid_id(value, label):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("Invalid " + label + ": " + str(value))
    return value


def asset_path(root, relative):
    string(relative, "asset path")
    p = Path(relative)
    target = (root / p).resolve()
    if p.is_absolute() or not target.is_relative_to(root.resolve()) or target == root.resolve() or not target.is_file():
        raise ValueError("Missing or unsafe project asset: " + relative)
    return target


def validate(data, root):
    if data.get("schema_version") != 1 or data.get("fps") != 24:
        raise ValueError("Use schema_version 1 and delivery fps 24")
    string(data.get("title"), "title")
    string(data.get("style"), "style")
    if data.get("style_id","custom") not in {"custom",*STYLES}:
        raise ValueError("Unknown style preset")
    steps=data.get("image_steps",28)
    if type(steps) is not int or not 4<=steps<=50:raise ValueError("image_steps must be 4..50")
    if "image_negative_prompt" in data and not isinstance(data["image_negative_prompt"],str):raise ValueError("image_negative_prompt must be text")
    if data.get("image_model") not in {k for k,v in CATALOG.items() if v["role"]=="image"} or data.get("motion_model") not in {k for k,v in CATALOG.items() if v["role"]=="video"}:
        raise ValueError("Choose model IDs from the catalogue")
    if data.get("character_views", "basic") not in ("basic", "full"):
        raise ValueError("character_views must be basic or full")
    seen = set()
    for group in ("characters", "locations"):
        if not isinstance(data.get(group), list):
            raise ValueError(group+" must be a list")
        for item in data[group]:
            key = valid_id(item["id"], group+" ID")
            if key in seen:
                raise ValueError("Duplicate asset ID " + key)
            seen.add(key)
            string(item["description"], key+" description")
            if item.get("reference"):
                asset_path(root,item["reference"])
            elif data["image_model"] == "import":
                raise ValueError("Import mode needs a path for " + key)
    shot_ids = set()
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValueError("At least one shot required")
    cast = {a["id"] for a in data["characters"]}
    places = {a["id"] for a in data["locations"]}
    for shot in shots:
        key = valid_id(shot["id"], "shot ID")
        if key in shot_ids:
            raise ValueError("Duplicate shot " + key)
        shot_ids.add(key)
        if type(shot["frames"]) is not int or not 12 <= shot["frames"] <= 96:
            raise ValueError("Each shot must be 12..96 frames (0.5–4 seconds); split longer beats")
        if type(shot["seed"]) is not int or not 0 <= shot["seed"] <= 2147483647:
            raise ValueError("Invalid seed")
        if not isinstance(shot.get("characters"), list) or not set(shot["characters"]) <= cast:
            raise ValueError("Unknown shot character")
        if shot.get("location") is not None and shot["location"] not in places:
            raise ValueError("Unknown shot location")
        string(shot["board_prompt"], "board prompt")
        string(shot["motion_prompt"], "motion prompt")
        dialogue=shot.get("dialogue",[])
        if not isinstance(dialogue,list):raise ValueError("dialogue must be a list")
        for line in dialogue:
            if line.get("speaker") not in cast|{"NARRATOR"}:raise ValueError("Unknown dialogue speaker")
            string(line.get("text"),"dialogue text")
            if "performance" in line and not isinstance(line["performance"],str):raise ValueError("Invalid performance direction")
        if "negative_prompt" in shot and not isinstance(shot["negative_prompt"], str):
            raise ValueError("negative_prompt must be text")
        if shot.get("reference"):
            asset_path(root,shot["reference"])
        elif data["image_model"] == "import":
            raise ValueError("Import mode needs a board reference for " + key)
    post = data.get("post", {})
    for key in ("audio", "captions"):
        if post.get(key):
            asset_path(root,post[key])
    steps=data.get("motion_steps",20)
    if type(steps) is not int or not 4<=steps<=40:
        raise ValueError("motion_steps must be 4..40")
    return data


def load(root):
    root = Path(root).resolve()
    return validate(read(root/"project.json"), root)


def resource_report(root):
    root.mkdir(parents=True,exist_ok=True)
    result={"cpu":os.cpu_count(), "disk_free_gib":round(shutil.disk_usage(root).free/2**30,2),"gpu":None}
    try:
        lines=Path("/proc/meminfo").read_text().splitlines()
        result["ram_free_gib"]=round(int(next(x for x in lines if x.startswith("MemAvailable:")).split()[1])/1024**2,2)
        limit=Path("/sys/fs/cgroup/memory.max").read_text().strip()
        if limit!="max":
            result["ram_free_gib"]=max(0,min(result["ram_free_gib"],round((int(limit)-int(Path("/sys/fs/cgroup/memory.current").read_text()))/2**30,2)))
    except (OSError, ValueError, StopIteration):
        pass
    try:
        output=subprocess.check_output(["nvidia-smi","--query-gpu=name,memory.total,memory.free","--format=csv,noheader,nounits"],text=True,stderr=subprocess.DEVNULL).splitlines()[0]
        name,total,free=output.rsplit(",",2)
        result.update(gpu=name.strip(),vram_gib=round(int(total)/1024,2),vram_free_gib=round(int(free)/1024,2))
    except (OSError, subprocess.CalledProcessError, IndexError, ValueError):
        pass
    return result


def required_gpu(root,model):
    info=CATALOG[model]
    status=resource_report(root)
    print("MCV RESOURCES",json.dumps(status),flush=True)
    if info["local"] and (not status["gpu"] or status.get("vram_free_gib",0)<info["vram_free_gib"] or status.get("ram_free_gib",0)<info["ram_free_gib"] or status["disk_free_gib"]<5):
        raise RuntimeError("Insufficient available GPU/RAM/disk; use imported assets/manual renderer or wait for authorized GPU.")
    return status


def asset_target(root,item,group):
    return root/"references"/group/item["id"]/"front.png"


def output_paths(root,p,stage):
    if stage=="design":
        files=[]
        for group in ("characters","locations"):
            for item in p[group]:
                front=asset_target(root,item,group)
                files.append(front)
                if group=="characters" and not item.get("reference") and CATALOG[p["image_model"]]["local"]:
                    views=list(VIEWS) if p.get("character_views")=="full" else list(VIEWS)[:4]
                    files.extend(front.parent/(v+".png") for v in views if v!="front")
        return files
    return [root/"boards"/(s["id"]+".png") for s in p["shots"]]


def approved_signature(root,p,stage):
    paths=output_paths(root,p,stage)
    missing=[str(x.relative_to(root)) for x in paths if not x.is_file()]
    if missing:
        raise ValueError("Missing assets: "+", ".join(missing))
    from PIL import Image
    for image in paths:
        with Image.open(image) as im: im.verify()
    # Scope review to visual inputs, not unrelated post-production settings.
    spec={key:p.get(key) for key in ("style","style_id","image_model","image_steps","image_negative_prompt","character_views","characters","locations")}
    groups=("characters","locations")
    if stage=="boards":
        groups+=("shots",)
        spec["shots"]=p["shots"]
        spec["design"]=approved_signature(root,p,"design")
        spec["manifest"]=verified_manifest(root,p)[1]
    inputs=[(a["reference"],shotpack.digest(asset_path(root,a["reference"]))) for group in groups for a in p[group] if a.get("reference")]
    return fingerprint([spec,inputs,[(str(x.relative_to(root)),shotpack.digest(x)) for x in paths]])


def approve(root,p,stage):
    if stage=="boards":
        require_approval(root,p,"design")
        verified_manifest(root,p)
    path=root/"state"; path.mkdir(exist_ok=True)
    shotpack.atomic_json(path/(stage+"_approved.json"),{"signature":approved_signature(root,p,stage)})
    print("Approved",stage,flush=True)


def require_approval(root,p,stage):
    try:
        signature=read(root/"state"/(stage+"_approved.json"))["signature"]
    except (OSError, ValueError, KeyError):
        raise ValueError("Review and explicitly approve "+stage+" first") from None
    if signature!=approved_signature(root,p,stage):
        raise ValueError(stage+" changed; review the new version before continuing")


def expected_manifest(root,p):
    shots=[]; current=0
    for row in p["shots"]:
        path=root/"boards"/(row["id"]+".png")
        shots.append({"id":row["id"],"image":str(path.relative_to(root)), "sha256":shotpack.digest(path),
            "start_frame":current,"end_frame":current+row["frames"],"frames":row["frames"],"seed":row["seed"],
            "motion_prompt":row["motion_prompt"],"negative_prompt":row.get("negative_prompt",NEGATIVE)})
        current+=row["frames"]
    return {"fps":24,"frames":current,"shots":shots}


def make_manifest(root,p):
    shotpack.atomic_json(root/"shot_manifest.json",expected_manifest(root,p))
    shotpack.load_pack(root)


def verified_manifest(root,p):
    pack,sha=shotpack.load_pack(root)
    if pack!=expected_manifest(root,p):
        raise ValueError("Manifest differs from the project; rerun boards and review.")
    return pack,sha


def atomic_copy_image(src,dst,size):
    from PIL import Image,ImageOps
    dst.parent.mkdir(parents=True,exist_ok=True)
    tmp=dst.with_suffix(".tmp.png")
    with Image.open(src) as im:
        ImageOps.fit(im.convert("RGB"),size).save(tmp)
    tmp.replace(dst)


def progress(i,total,name):
    print("MCV_PROGRESS "+json.dumps({"done":i,"total":total,"detail":name}),flush=True)


def export_signature(root,plan,pack,sha):
    sources=[(key,shotpack.digest(asset_path(root,plan["post"][key]))) for key in ("audio","captions") if plan.get("post",{}).get(key)]
    return fingerprint([plan,sha,sources,[shotpack.digest(root/"approved"/(s["id"]+".mp4")) for s in pack["shots"]]])
