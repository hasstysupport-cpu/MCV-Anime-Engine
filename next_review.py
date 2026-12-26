"""Four-panel candidate review. Deliberately separate from full production."""
import argparse, json, shutil, tempfile, zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageStat
import studio_next as s
from film_pack import event, progress, sha
from cinema_openfield import image_ok, save_image

PAIRS=(("HERO","front"),("HERO","three_quarter"),("AMMAR","front"),("AMMAR","three_quarter"))
SIZE=(640,896)

def render(work,cli):
    root=s.base(work)/"review_v1";root.mkdir(parents=True,exist_ok=True)
    for i,(cid,angle) in enumerate(PAIRS):
        ref=s.reference(work,cid) if angle=="front" else root/(cid+"_front.png")
        desc=s.art.CAST[cid][2]
        facing=s.art.VIEWS[angle]
        prompt=(desc+". "+facing+". Preserve facial identity and outfit, natural young adult or mature adult proportions as appropriate; "
                "expressive slightly larger anime head, anatomically correct neck, shoulders, arms, legs and shoes, "
                "not toddler or extreme chibi proportions. Fully clothed. Single isolated character on plain ivory background. "+s.STYLE)
        seed=int(s.digest(["review-v1",cid,angle])[:8],16)%2**31
        sig=s.digest([s.ENGINE,s.MODELS["flux"][4],s.MODELS["qwen"][4],s.MODELS["fluxvae"][4],prompt,SIZE,seed,sha(ref)])
        out=root/(cid+"_"+angle+".png")
        if not image_ok(out,sig,*SIZE):
            event("مراجعة "+cid+" / "+angle)
            with tempfile.TemporaryDirectory(dir=root) as temp:
                p=Path(temp)/"render.png"
                metrics=s.launch(s.flux_args(cli,work,prompt,SIZE,seed,p,[ref]),work)
                with Image.open(p) as im:
                    if im.size!=SIZE or max(ImageStat.Stat(im.convert("RGB")).stddev)<2:raise RuntimeError("Invalid panel")
                    save_image(im.convert("RGB"),out,sig,dict(approval="UNREVIEWED",metrics=metrics,prompt=prompt,reference=sha(ref)))
        progress(i+1,len(PAIRS),cid+"/"+angle)
    return make_sheet(root)

def make_sheet(root):
    canvas=Image.new("RGB",(1280,1980),"#f4eee3");d=ImageDraw.Draw(canvas)
    regular=s.art.pick_font(30);bold=s.art.pick_font(38,True)
    d.text((54,35),"MCV STUDIO / CAST REVIEW",font=bold,fill="#22202a")
    d.text((54,90),"4 candidates — unreviewed",font=regular,fill="#704d40")
    d.line((54,142,1226,142),fill="#9a493c",width=3)
    for i,(cid,angle) in enumerate(PAIRS):
        x=50+(i%2)*600;y=174+(i//2)*884
        with Image.open(root/(cid+"_"+angle+".png")) as im:
            pic=ImageOps.contain(im.convert("RGB"),(570,798))
        canvas.paste(pic,(x+(570-pic.width)//2,y+(798-pic.height)//2))
        d.text((x,y+808),cid+" / "+angle.replace("_"," ").upper(),font=regular,fill="#29252b")
    path=root/"contact.png";tmp=root/"contact.tmp.png";canvas.save(tmp);tmp.replace(path)
    return path

def pack(root):
    files=[root/"contact.png"]
    for cid,angle in PAIRS:files.extend(root/(cid+"_"+angle+ext) for ext in (".png",".json"))
    out=root/"MCV_Next_Cast_Review.zip";tmp=out.with_suffix(".tmp.zip")
    with zipfile.ZipFile(tmp,"w",zipfile.ZIP_STORED) as z:
        for p in files:z.write(p,p.name)
        z.writestr("manifest.json",json.dumps({"approval":"UNREVIEWED","files":{p.name:sha(p) for p in files}}))
    with zipfile.ZipFile(tmp) as z:
        if z.testzip():raise RuntimeError("corrupt zip")
    tmp.replace(out);return out
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--work",required=True);p.add_argument("--cli",required=True);a=p.parse_args()
    work=Path(a.work);sheet=render(work,a.cli);print("CONTACT",sheet,flush=True);print("ZIP",pack(sheet.parent),flush=True)
