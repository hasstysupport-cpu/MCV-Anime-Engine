"""MCV production command line: predictable JSON in, verified artifacts out."""
import argparse
import contextlib
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

from studio import project as p
from studio.styles import effective_style
from tools import shotpack


def image_engine(root,config,comfy,cache,local):
    if not local:return None, contextlib.nullcontext()
    model=config["image_model"]
    p.required_gpu(cache,model)
    if model=="flux-klein":
        from studio import comfy_backend as b
        b.setup_models(cache,comfy,"design","wan4")
        return b,b.Server(comfy,root)
    from studio.sdxl_backend import ImageWorker
    return ImageWorker(model,cache,config),contextlib.nullcontext()


def run_design(root,config,comfy,cache):
    local=any(not row.get("reference") for group in ("characters","locations") for row in config[group])
    b,context=image_engine(root,config,comfy,cache,local)
    paths=p.output_paths(root,config,"design")
    with context as server:
        done=0
        for group in ("characters","locations"):
            for i,row in enumerate(config[group]):
                front=p.asset_target(root,row,group)
                size=(512,704) if group=="characters" else (768,432)
                print("MCV_STATUS "+row["id"]+" / reference",flush=True)
                if row.get("reference"):
                    p.atomic_copy_image(p.asset_path(root,row["reference"]),front,size)
                else:
                    desc=effective_style(config)+". "+row["description"]
                    b.render_image(server,front,desc+". "+(p.VIEWS["front"] if group=="characters" else "Empty establishing shot, no characters"),[],size,2000+i)
                done+=1;p.progress(done,len(paths),row["id"])
                if group=="characters" and not row.get("reference"):
                    views=list(p.VIEWS) if config.get("character_views")=="full" else list(p.VIEWS)[:4]
                    for j,view in enumerate(views[1:],1):
                        print("MCV_STATUS "+row["id"]+" / "+view,flush=True)
                        b.render_image(server,front.parent/(view+".png"),desc+". "+p.VIEWS[view]+". Exact reference identity, plain background.",[front],size,2000+i*50+j)
                        done+=1;p.progress(done,len(paths),row["id"]+"/"+view)
    review_sheet(root,paths,"design")
    print("Review references before approval.",flush=True)


def review_sheet(root,paths,stage):
    if not paths:return
    from PIL import Image,ImageDraw,ImageOps
    # Limit to 48 thumbnails per page to avoid giant mobile/Colab images.
    dest=root/"review";dest.mkdir(exist_ok=True)
    for page in range(0,len(paths),48):
        batch=paths[page:page+48]; w,h=240,160; cols=3
        image=Image.new("RGB",(cols*w,math.ceil(len(batch)/cols)*(h+24)),(17,24,39))
        draw=ImageDraw.Draw(image)
        for i,path in enumerate(batch):
            with Image.open(path) as im: tile=ImageOps.contain(im.convert("RGB"),(w,h))
            x=i%cols*w;y=i//cols*(h+24)
            image.paste(tile,(x+(w-tile.width)//2,y+(h-tile.height)//2))
            draw.text((x+6,y+h+3),path.parent.name+"/"+path.stem,fill="#e7c88e")
        image.save(dest/f"{stage}_{page//48+1:03}.jpg",quality=92)


def boards(root,config,comfy,cache):
    p.require_approval(root,config,"design")
    local=any(not s.get("reference") for s in config["shots"])
    b,context=image_engine(root,config,comfy,cache,local)
    root.joinpath("boards").mkdir(exist_ok=True)
    cast={x["id"]:x for x in config["characters"]}
    places={x["id"]:x for x in config["locations"]}
    with context as server:
        for i,row in enumerate(config["shots"]):
            dest=root/"boards"/(row["id"]+".png")
            print("MCV_STATUS Board "+row["id"],flush=True)
            if row.get("reference"):
                p.atomic_copy_image(p.asset_path(root,row["reference"]),dest,(768,432))
            else:
                refs=[p.asset_target(root,cast[x],"characters") for x in row["characters"]]
                descriptions=[cast[x]["description"] for x in row["characters"]]
                if row.get("location"):
                    descriptions.append(places[row["location"]]["description"])
                    if config["image_model"]=="flux-klein" or not refs:
                        refs.append(p.asset_target(root,places[row["location"]],"locations"))
                maximum=2 if config["image_model"]=="flux-klein" else 1
                if len(refs)>maximum:
                    raise ValueError(f"Selected model supports {maximum} reference(s); supply a composed board or split this shot")
                prompt=effective_style(config)+". "+". ".join(descriptions)+". "+row["board_prompt"]+". Preserve provided identities and costumes. Single composed frame."
                b.render_image(server,dest,prompt,refs,(768,432),row["seed"])
            p.progress(i+1,len(config["shots"]),row["id"])
    p.make_manifest(root,config)
    review_sheet(root,p.output_paths(root,config,"boards"),"boards")
    print("Review frame composition before approval.",flush=True)


def motion(root,config,comfy,cache,limit):
    p.require_approval(root,config,"design")
    p.require_approval(root,config,"boards")
    pack,manifest_sha=shotpack.load_pack(root)
    model=config["motion_model"]; target=root/"drafts"; target.mkdir(exist_ok=True)
    pending=[row for row in pack["shots"] if not shotpack.approved(root/"approved",row,manifest_sha,24)]
    if not p.CATALOG[model]["local"]:
        # No external API call: explicit manual handoff and exact prompts.
        result={"model":model,"provider":p.CATALOG[model].get("url"),"shots":[dict(row,duration_seconds=row["frames"]/24) for row in pending[:limit]]}
        shotpack.atomic_json(root/"motion_handoff.json",result)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return
    if not pending:
        print("No missing approved shots");return
    p.required_gpu(cache,model)
    from studio import comfy_backend as b
    b.setup_models(cache,comfy,"motion",model)
    with b.Server(comfy,root) as server:
        for i,row in enumerate(pending[:limit]):
            key=row["id"];dest=target/(key+".mp4");meta=target/(key+".json")
            settings={"manifest":manifest_sha,"model":model,"steps":config.get("motion_steps",20),"shot":row}
            sig=p.fingerprint(settings)
            try:
                old=p.read(meta)
                if old=={"signature":sig,"sha256":shotpack.digest(dest)}:
                    print("Verified cached draft",key);continue
            except (OSError,ValueError,KeyError):pass
            print("MCV_STATUS Motion "+key,flush=True)
            count=1+4*math.ceil(row["frames"]*16/24/4)
            refs=server.ref(root/row["image"])
            paths=server.run(b.wan_graph(row["motion_prompt"],refs,count,row["seed"],model,row["negative_prompt"],config.get("motion_steps",20)))
            if len(paths)!=count:raise RuntimeError("Unexpected native frame count")
            with tempfile.TemporaryDirectory(dir=target) as tmp:
                temp=Path(tmp)
                for j,path in enumerate(paths):
                    b.verify_image(path,(576,320));shutil.copyfile(path,temp/f"{j:05}.png")
                raw=temp/"native.mp4"
                shotpack.ff(["-framerate","16","-i",temp/"%05d.png","-c:v","libx264","-pix_fmt","yuv420p",raw])
                if shotpack.probe(raw)!=(count,16,576,320):raise RuntimeError("Native video verification failed")
                raw.replace(dest)
            shotpack.atomic_json(meta,{"signature":sig,"sha256":shotpack.digest(dest)})
            for path in paths:path.unlink(missing_ok=True)
            p.progress(i+1,min(limit,len(pending)),key)
    print("Drafts saved. Approve each viewed clip with accept AFTER visual inspection.")


def assemble(root,config):
    p.require_approval(root,config,"boards")
    output=root/"exports";output.mkdir(exist_ok=True)
    silent=output/"silent.mp4"
    shotpack.assemble(root,root/"approved",silent)
    post=config.get("post",{})
    pack,sha=p.verified_manifest(root,config)
    signature=p.export_signature(root,config,pack,sha)
    if not (post.get("audio") or post.get("captions")):
        shotpack.atomic_json(output/"export.json",{"signature":signature,"sha256":shotpack.digest(silent)})
        return silent
    duration=sum(row["frames"] for row in config["shots"])/24
    args=["-i",silent]; maps=["-map","0:v:0"];index=1
    if post.get("audio"):
        audio=p.asset_path(root,post["audio"])
        info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration:stream=codec_type","-of","json",str(audio)]))
        if not any(x.get("codec_type")=="audio" for x in info.get("streams",[])) or abs(float(info["format"]["duration"])-duration)>1/24+0.001:
            raise ValueError("Supply dialogue/mix aligned to the project length within one frame.")
        args+=["-i",audio];maps+=["-map",f"{index}:a:0","-c:a","aac","-b:a","192k"];index+=1
    if post.get("captions"):
        sub=p.asset_path(root,post["captions"])
        if sub.suffix.lower()!=".srt":raise ValueError("Supply UTF-8 SRT captions")
        args+=["-i",sub];maps+=["-map",f"{index}:s:0","-c:s","mov_text"]
    with tempfile.TemporaryDirectory(dir=output) as temp:
        final=Path(temp)/"final.mp4"
        shotpack.ff([*args,*maps,"-c:v","copy","-t",f"{duration:.8f}","-movflags","+faststart",final])
        if shotpack.probe(final)!=(sum(s["frames"] for s in config["shots"]),24,1280,720):raise ValueError("Final video verification failed")
        final.replace(output/"final.mp4")
    shotpack.atomic_json(output/"export.json",{"signature":signature,"sha256":shotpack.digest(output/"final.mp4")})
    print("Viewed caption track must still be checked in final player.")
    return output/"final.mp4"


def restore(root, archive):
    import zipfile
    import stat
    # Restore only into a new/empty project; never overwrite approved work.
    root.mkdir(parents=True,exist_ok=True)
    if any(root.iterdir()):raise ValueError("Restore into an empty project directory")
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        dest=Path(tmp)
        with zipfile.ZipFile(archive) as z:
            entries=z.infolist()
            if len(entries)>50000 or sum(x.file_size for x in entries)>20*2**30:
                raise ValueError("Archive exceeds safe restore limits")
            seen=set()
            for entry in entries:
                target=(dest/entry.filename).resolve()
                if entry.filename in seen or not target.is_relative_to(dest) or Path(entry.filename).is_absolute() or stat.S_ISLNK(entry.external_attr>>16):
                    raise ValueError("Unsafe or duplicate ZIP member")
                seen.add(entry.filename)
            z.extractall(dest)
        p.load(dest)
        if (dest/"shot_manifest.json").is_file():shotpack.load_pack(dest)
        for item in dest.iterdir():shutil.move(str(item),root/item.name)
    print("Restored local checkpoint",root)


def checkpoint(root):
    # Only local project files; never copy model weights or secret files to an upload.
    import zipfile
    dest=root/"checkpoint.zip";tmp=root/"checkpoint.part"
    groups=("references","boards","review","state","drafts","approved","exports","preproduction")
    with zipfile.ZipFile(tmp,"w",zipfile.ZIP_STORED) as z:
        files=[root/"project.json",root/"shot_manifest.json",root/"motion_handoff.json"]
        for group in groups:
            files.extend(x for x in (root/group).rglob("*") if x.is_file() and not x.is_symlink() and x.suffix in (".png",".jpg",".json",".mp4",".md",".csv",".txt"))
        files.extend(p.asset_path(root,row["reference"]) for group in ("characters","locations","shots") for row in p.load(root)[group] if row.get("reference"))
        for k in ("audio","captions"):
            path=p.load(root).get("post",{}).get(k)
            if path:files.append(p.asset_path(root,path))
        for f in sorted(set(files)):
            if f.is_file() and f.is_relative_to(root) and ".tmp." not in f.name:z.write(f,f.relative_to(root))
    tmp.replace(dest)
    print("Local checkpoint:",dest)
    return dest


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project",type=Path,required=True)
    parser.add_argument("--comfy",type=Path,default=Path("/content/mcv-studio-runtime/ComfyUI"))
    parser.add_argument("--cache",type=Path,default=Path("/content/mcv-studio-runtime"))
    sub=parser.add_subparsers(dest="action",required=True)
    for name in ("catalog","styles","preflight","screenplay","design","boards","status","assemble","share","checkpoint"):sub.add_parser(name)
    a=sub.add_parser("draft-story")
    a.add_argument("--brief-file",type=Path,required=True)
    a.add_argument("--style",default="cel-classic")
    a.add_argument("--limit",type=int,default=4)
    a.add_argument("--device",choices=["cpu","gpu"],default="cpu")
    a.add_argument("--image-model",default="flux-klein")
    a.add_argument("--motion-model",default="wan4")
    a=sub.add_parser("approve");a.add_argument("stage",choices=["design","boards"])
    a=sub.add_parser("motion");a.add_argument("--limit",type=int,default=1)
    a=sub.add_parser("accept");a.add_argument("id");a.add_argument("video",type=Path)
    a=sub.add_parser("restore");a.add_argument("archive",type=Path)
    args=parser.parse_args(argv);root=args.project.resolve()
    try:
        if args.action=="catalog":print(json.dumps(p.CATALOG,ensure_ascii=False,indent=2));return
        if args.action=="styles":
            from studio.styles import STYLES
            print(json.dumps(STYLES,ensure_ascii=False,indent=2));return
        if args.action=="draft-story":
            from studio.planner import draft
            draft(root,args.brief_file.read_text(),args.style,args.limit,args.device,args.image_model,args.motion_model,args.cache)
            return
        if args.action=="restore":restore(root,args.archive);return
        config=p.load(root)
        if args.action=="preflight":
            print(json.dumps({"title":config["title"],"shots":len(config["shots"]),"seconds":sum(s["frames"] for s in config["shots"])/24,"resources":p.resource_report(root),"image":p.CATALOG[config["image_model"]],"motion":p.CATALOG[config["motion_model"]]},ensure_ascii=False,indent=2))
        elif args.action=="screenplay":
            from studio.screenplay import export
            export(root,config)
        elif args.action=="design":run_design(root,config,args.comfy,args.cache)
        elif args.action=="boards":boards(root,config,args.comfy,args.cache)
        elif args.action=="approve":p.approve(root,config,args.stage)
        elif args.action=="motion":
            if not 1<=args.limit<=100:raise ValueError("limit must be 1..100")
            motion(root,config,args.comfy,args.cache,args.limit)
        elif args.action=="accept":
            p.require_approval(root,config,"design");p.require_approval(root,config,"boards")
            shotpack.accept(root,root/"approved",args.id,args.video)
        elif args.action=="status":
            for stage in ("design","boards"):
                try:p.require_approval(root,config,stage);state="approved"
                except ValueError:state="needs review"
                print(stage,state)
            if (root/"shot_manifest.json").is_file():shotpack.status(root,root/"approved")
        elif args.action=="assemble":assemble(root,config)
        elif args.action=="share":
            from studio.share_preview import burn
            burn(root,config)
        else:checkpoint(root)
    except (OSError,ValueError,KeyError,TypeError,IndexError,RuntimeError,subprocess.CalledProcessError) as e:
        parser.exit(1,f"MCV: {e}\n")

if __name__=="__main__":main()
