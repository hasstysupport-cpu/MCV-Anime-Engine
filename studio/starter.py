"""Reproducible, original one-shot CPU assembly starter; not neural motion."""
import argparse
import copy
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter,ImageChops,ImageEnhance
from studio import cli,project as p
from studio.share_preview import burn
from tools import shotpack

REPO=Path(__file__).resolve().parents[1]
ASSETS=REPO/"examples/last-lantern/assets"
CANONICAL=REPO/"examples/studio/project.json"

def prepare_config(root):
    plan=copy.deepcopy(p.read(CANONICAL))
    if len(plan["shots"])!=1 or plan["shots"][0]["id"]!="S001" or plan["shots"][0]["frames"]!=60:
        raise ValueError("The canonical starter example requires one 60-frame S001 shot.")
    plan.update(image_model="import",motion_model="external")
    plan["characters"][0]["reference"]="assets/keeper.jpg"
    plan["locations"][0]["reference"]="assets/lighthouse.jpg"
    shot=plan["shots"][0]
    shot.update(reference="assets/S001.jpg",action="The keeper watches the sea from beside a table lantern.",motion_prompt="CPU fixture: localized lantern light flicker and a distant blinking beacon, fixed camera; no facial motion or lip sync.")
    plan["post"]={"audio":"assets/dialogue.wav","captions":"assets/captions.srt"}
    p.validate(plan,root);shotpack.atomic_json(root/"project.json",plan)
    return plan

def make_clip(root):
    reference=Image.open(root/"assets/S001.jpg").convert("RGB")
    n=60;w,h=reference.size; assert (w,h)==(768,432)
    # Fixed camera and identity. The area around the lantern flickers, plus a
    # tiny distant light in the sea window. No attempt to fake face animation.
    lantern=Image.new("L",(w,h));d=ImageDraw.Draw(lantern)
    d.ellipse((38,209,182,333),fill=220)
    lantern=lantern.filter(ImageFilter.GaussianBlur(32))
    boosted=ImageEnhance.Brightness(reference).enhance(1.18)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        td=Path(tmp)
        for i in range(n):
            t=i/24
            strength=.45+.20*math.sin(t*2*math.pi*2.3)+.08*math.sin(t*2*math.pi*4.1)
            frame=Image.composite(boosted,reference,lantern.point(lambda v:round(v*strength)))
            blink=math.exp(-((t-1.12)/.21)**2)+.40*math.exp(-((t-1.72)/.13)**2)
            glow=Image.new("RGB",(w,h));g=ImageDraw.Draw(glow)
            g.ellipse((667,206,673,212),fill=(round(236*blink),round(189*blink),round(95*blink)))
            glow=glow.filter(ImageFilter.GaussianBlur(1.8))
            frame=ImageChops.add(frame,glow)
            frame.save(td/f"{i:04d}.png")
        drafts=root/"drafts";drafts.mkdir(exist_ok=True)
        video=drafts/"S001.mp4"
        shotpack.ff(["-framerate","24","-i",td/"%04d.png","-c:v","libx264","-crf","19","-pix_fmt","yuv420p","-frames:v","60",video])
        if shotpack.probe(video)!=(60,24,768,432):raise ValueError("Fixture clip verification failed")
    return video

def run(root):
    root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True)
    if any(root.iterdir()):raise ValueError("Select a new empty project folder. Existing work is never overwritten.")
    fixed=p.read(ASSETS/"checksums.json")
    if shotpack.digest(CANONICAL)!=fixed["canonical_sha256"]:
        raise ValueError("The canonical educational example changed. Review and update the starter fixture explicitly.")
    for name,digest in fixed["assets"].items():
        if Path(name).name!=name or shotpack.digest(ASSETS/name)!=digest:
            raise ValueError("Shipped starter asset hash mismatch: "+name)
    shutil.copytree(ASSETS,root/"assets")
    config=prepare_config(root)
    from studio.screenplay import export
    export(root,config)
    cli.run_design(root,config,None,None)
    # Only these fixed, shipped original demo assets are reviewed/accepted automatically.
    p.approve(root,config,"design")
    cli.boards(root,config,None,None)
    p.approve(root,config,"boards")
    video=make_clip(root)
    shotpack.accept(root,root/"approved","S001",video)
    master=cli.assemble(root,config)
    share=burn(root,config)
    archive=cli.checkpoint(root)
    print(json.dumps({"demo":"original CPU import/assembly fixture","master":str(master),"share":str(share),"checkpoint":str(archive),"duration_seconds":2.5,"frames":60},indent=2))
    return share

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project",type=Path,required=True)
    run(parser.parse_args().project)
