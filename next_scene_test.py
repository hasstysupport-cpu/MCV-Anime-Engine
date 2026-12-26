"""Short two-character motion proof using the new cast review, not a completed opening."""
import argparse,json,subprocess,tempfile
from pathlib import Path
from PIL import Image,ImageOps,ImageStat
import studio_next as s
from film_pack import event,sha
from cinema_openfield import image_ok,save_image
from film_pipeline import atomic_json

SIZE=(896,512)
VIDEO_SIZE=(576,320)
FRAMES=49
SEED=5228
FRAME_PROMPT=(
 "Original cinematic Japanese hand-drawn 2D anime scene, two distinct fully clothed Arab men in a modest old Arabian room at night. "
 "The young dark-haired brown-eyed man wearing a white thobe from reference 1 stands LEFT of screen near a rectangular wooden doorway, looking right toward the mature dark-haired bearded man from reference 2 on the RIGHT. "
 "The mature man wears the same clothes as reference 2. One person per reference, do not blend faces. Both men's faces visible, waist-up medium-wide eye-level framing, natural adult proportions and recognizable silhouettes. "
 "The older man holds an open palm in a restrained cautionary gesture; the young man pauses and looks worried. Muted amber lantern light and cool blue shadows, ordinary plaster walls and wooden furniture, precise ink lines, cel shading, full widescreen image, no panels, no text."
)
MOTION_PROMPT=(
 "Continuous hand-drawn 2D anime suspense shot in a modest dark room. Keep the two men and doorway in the exact positions; no scene change or camera movement. "
 "The older bearded man at right slowly raises one hand a little in a calm warning gesture, then holds it still. The young man at left turns his eyes and slightly turns his head toward the older man, blinks once, and pauses. "
 "Subtle breathing and cloth motion. Preserve both distinct reference faces, their clothing, hands, anatomy, and clean linework. Stable background and lighting."
)

def setup(work):
    work=Path(work);root=s.base(work)/"opening_test_v1";root.mkdir(parents=True,exist_ok=True)
    return work,root
def draw(work,cli):
    work,root=setup(work);review=s.base(work)/"review_v1"
    refs=[review/"HERO_front.png",review/"AMMAR_front.png"]
    for p in refs:
        if not p.is_file():raise FileNotFoundError("Run the cast review first: "+str(p))
    sig=s.digest(["opening-test-v1",s.ENGINE,[s.MODELS[k][4] for k in ("flux","qwen","fluxvae")],[sha(p) for p in refs],FRAME_PROMPT,SIZE,SEED])
    out=root/"two_shot.png"
    if image_ok(out,sig,*SIZE):return out
    event("رسم خوف وعمار في كادر واحد")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        p=Path(tmp)/"frame.png"
        metrics=s.launch(s.flux_args(cli,work,FRAME_PROMPT,SIZE,SEED,p,refs),work)
        with Image.open(p) as im:
            im=im.convert("RGB")
            if im.size!=SIZE or max(ImageStat.Stat(im).stddev)<2:raise RuntimeError("Invalid frame")
            save_image(im,out,sig,dict(approval="UNREVIEWED",metrics=metrics,reference_hashes=[sha(p) for p in refs],prompt=FRAME_PROMPT))
    return out

def animate(work,cli,key="wan4"):
    work,root=setup(work);shot=root/"two_shot.png"
    with Image.open(shot) as im:
        ref=root/"motion_input.png";ImageOps.fit(im.convert("RGB"),VIDEO_SIZE,Image.Resampling.LANCZOS).save(ref)
    sig=s.digest(["opening-test-v1",s.ENGINE,s.MODELS[key][4],s.MODELS["t5"][4],s.MODELS["wanvae"][4],sha(ref),MOTION_PROMPT,VIDEO_SIZE,FRAMES,SEED])
    out=root/(key+".mp4");meta=out.with_suffix(".json")
    if out.is_file() and meta.is_file():
        old=json.loads(meta.read_text())
        if old.get("signature")==sig and old.get("sha256")==sha(out):
            s.probe_video(out,FRAMES,VIDEO_SIZE);return out
    # Download one quantization at a time to save bandwidth and disk.
    s.GROUPS["opening_motion"]=(key,"t5","wanvae")
    s.fetch_models(work,"opening_motion")
    event("تحريك الكادر الافتتاحي "+key)
    with tempfile.TemporaryDirectory(dir=root) as temp:
        p=Path(temp);pattern=p/"frame_%05d.png"
        metrics=s.launch(s.motion_args(cli,work,key,MOTION_PROMPT,ref,pattern,VIDEO_SIZE,FRAMES,SEED),work)
        imgs=sorted(p.glob("frame_*.png"))
        if len(imgs)!=FRAMES:raise RuntimeError(f"Expected {FRAMES} frames, got {len(imgs)}")
        first=int(imgs[0].stem.split("_")[-1])
        if imgs!=[p/f"frame_{i:05d}.png" for i in range(first,first+FRAMES)]:raise RuntimeError("Incomplete frame sequence")
        for i in (0,FRAMES//2,FRAMES-1):
            with Image.open(imgs[i]) as im:
                if im.size!=VIDEO_SIZE or max(ImageStat.Stat(im.convert("RGB")).stddev)<2:raise RuntimeError("Bad video frame")
        tmp=p/"video.mp4"
        subprocess.run(["ffmpeg","-y","-v","error","-framerate","16","-start_number",str(first),"-i",str(pattern),"-c:v","libx264","-pix_fmt","yuv420p","-crf","17","-threads","2","-movflags","+faststart",str(tmp)],check=True)
        details=s.probe_video(tmp,FRAMES,VIDEO_SIZE);tmp.replace(out)
        atomic_json(meta,dict(signature=sig,sha256=sha(out),approval="UNREVIEWED",metrics=metrics,video=details))
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--work",required=True);p.add_argument("--cli",required=True);p.add_argument("--stage",choices=["frame","wan4","wan5"],required=True);a=p.parse_args()
    output=draw(a.work,a.cli) if a.stage=="frame" else animate(a.work,a.cli,a.stage)
    print("VERIFIED OUTPUT",output,flush=True)
