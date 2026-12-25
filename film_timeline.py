"""Retiming and shot planning from measured dialogue boundaries."""
from pathlib import Path
import json, math
FPS=24
MAX_FRAMES=240
# Only S01 has no clean raw source shots in the existing package. Rebuild it
# from the approved-style original characters, room and prop references.
OPENING=[
 ("Macro shot of the door handle and a trembling hand; moody inked 2D anime","props/DOOR_HANDLE.png"),
 ("Wide view of the threshold at night, dim lamp, the outside stays empty","places/S01_Threshold.png"),
 ("Close-up of the young Arab male protagonist, black tousled hair, beige shirt, dark vest, worried eyes","cast/HERO.png"),
 ("Medium close-up of Ammar speaking calmly from the shadow, dark hair and original clothing","cast/AMMAR.png"),
 ("Over-the-shoulder view toward the empty outside, soft wind and dramatic lighting","places/S01_Threshold.png"),
 ("Low angle of the protagonist's shoe stopping just inside the threshold, no morphing","places/S01_Threshold.png"),
 ("Close-up of the protagonist's tense face and eyes with restrained breathing","cast/HERO.png"),
 ("Close-up of Ammar, controlled expression, dark dramatic interior","cast/AMMAR.png"),
 ("A closed old leather book on a wooden table, soft lantern light, dramatic still life","props/BOOK_ONE.png"),
 ("A young Arab boy with short dark hair reading in a modest family room","cast/CHILD.png"),
 ("Close insert of yellowed paper, book pages turn in warm daylight","props/BOOK_ONE.png"),
 ("Wide establishing shot of modest family home in warm light, cinematic 2D anime","places/S03_Family_TV_Room.png"),
]

def split_frames(total, weights):
    if total<len(weights):raise ValueError("Not enough frames")
    bounds=[0]+[round(total*sum(weights[:i])/sum(weights)) for i in range(1,len(weights))]+[total]
    return [b-a for a,b in zip(bounds,bounds[1:])]

def choose_reference(sid,prompt,asset_root):
    s=prompt.lower()
    casts={"ammar":"AMMAR","da jan":"DAJAN","dajan":"DAJAN","father":"FATHER","mother":"MOTHER","elder":"ELDER","boy":"CHILD","protagonist":"HERO","young adult arab man":"HERO","cleric":"CLERIC","seller":"SELLER"}
    # Portrait reference only for one-person close-ups; wide/multiple shots
    # use matching actual location reference instead of forcing a portrait.
    if any(x in s for x in ("close-up","close portrait","close up","profile")) and not any(x in s for x in ("with ","two ","three ","group","others")):
        for word,id in casts.items():
            if word in s:return f"cast/{id}.png"
    options=sorted((asset_root/"places").glob(sid+"*.png"))
    if options:
        keys=set(s.replace("_"," ").split())
        scored=sorted(options,key=lambda p:len(keys & set(p.stem.lower().split("_")[1:])),reverse=True)
        return "places/"+scored[0].name
    return None

def plan(source, audio):
    source=Path(source); audio=Path(audio)
    scenes=json.loads((audio/"timeline.json").read_text())["scenes"]
    queue=json.loads((source/"episode_queue.json").read_text())["scenes"]
    s02=json.loads((source/"inputs/S02_Motion/checkpoint_11-15.json").read_text())
    asset_root=source/"inputs/EP01_Assets";out=[]
    for s in scenes:
        sid=s["id"];total=s["end_frame"]-s["start_frame"]
        if sid=="S01":
            items=[{"id":f"S01_{i+1:03}","seconds":1,"image_prompt":p,"reference":r,
                    "motion_prompt":p+". Natural breathing, cinematic motion, preserve identity and geometry."} for i,(p,r) in enumerate(OPENING)]
        elif sid=="S02":
            items=[]
            fixes={2:"F02_airplane",6:"F07_school_boy"}
            for i,(name,dur) in enumerate(s02):
                a={"id":f"S02_{i+1:03}","seconds":dur,"raw":"S02_Motion/"+Path(name).name,
                   "motion_prompt":"Natural cinematic 2D anime motion, keep face, clothes and environment consistent."}
                if i in fixes:a["source_board"]=fixes[i];a.pop("raw")
                items.append(a)
        else:items=[dict(x) for x in queue[sid]]
        weights=[x["seconds"] for x in items]
        durations=split_frames(total,weights)
        # Snap proposed cuts to the closest actual voice boundary within
        # 0.75s. Preserve order and avoid creating extremely short pieces.
        boundaries=[0]
        voice_frames=sorted({round(l[k]*FPS/24000)-s["start_frame"]
                             for l in s["lines"] for k in ("start_sample","end_sample")})
        cursor=0
        for i,n in enumerate(durations[:-1]):
            cursor+=n
            candidates=[v for v in voice_frames if abs(v-cursor)<=18
                        and v-boundaries[-1]>=24 and total-v>=24*(len(durations)-i-1)]
            proposed=min(candidates,key=lambda v:abs(v-cursor)) if candidates else cursor
            if proposed<=boundaries[-1]:proposed=cursor
            boundaries.append(proposed)
        boundaries.append(total)
        durations=[b-a for a,b in zip(boundaries,boundaries[1:])]
        # Raw clips have finite verified lengths. If any original shot is
        # too short after snapping, fall back to the original allocation.
        if sid=="S02":durations=split_frames(total,weights)
        start=s["start_frame"];new=[]
        for i,(item,duration) in enumerate(zip(items,durations)):
            # Stay within tested 10-second clip budget. Split proportionally
            # and independently generate the continuation, never loop frames.
            pieces=math.ceil(duration/MAX_FRAMES)
            for j,n in enumerate(split_frames(duration,[1]*pieces)):
                x=dict(item);x["board_id"]=item["id"];x["id"]=f"{item['id']}_{j+1}" if pieces>1 else item["id"]
                x.update(start_frame=start,frames=n,render_frames=math.ceil(n/8)*8+1)
                x["end_frame"]=start+n
                x["speakers"]=sorted({l["speaker"] for l in s["lines"] if l["start_sample"]*FPS/24000<start+n and l["end_sample"]*FPS/24000>start})
                if "image_prompt" in x and not x.get("reference"):x["reference"]=choose_reference(sid,x["image_prompt"],asset_root)
                new.append(x);start+=n
        if start!=s["end_frame"]:raise RuntimeError("Scene frame mismatch")
        out.append({"id":sid,"frames":total,"shots":new})
    return out
