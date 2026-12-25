"""Build exact line-level timecodes from a supplied 24kHz mono recording set."""
import argparse, json, math, re, subprocess, wave
from pathlib import Path
from collections import defaultdict

FPS=24
def pcm(path):
    with wave.open(str(path),"rb") as w:
        params=(w.getframerate(),w.getnchannels(),w.getsampwidth())
        if params != (24000,1,2):
            raise ValueError(f"Unsupported source format {params}: {path.name}")
        return w.readframes(w.getnframes())

def timestamp(samples):
    ms=round(samples*1000/24000)
    h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def captions(text, start, end, max_chars=88):
    # Split long lines at word boundaries; interior timing is estimated by
    # text length, while every line's outer bounds match the supplied PCM.
    chunks=[]; cur=[]
    for word in text.split():
        if cur and len(" ".join(cur+[word]))>max_chars:
            chunks.append(" ".join(cur));cur=[]
        cur.append(word)
    if cur:chunks.append(" ".join(cur))
    total=sum(len(c) for c in chunks)
    if not total:return []
    result=[]; done=0
    for c in chunks:
        a=start+round((end-start)*done/total);done+=len(c)
        b=start+round((end-start)*done/total)
        result.append((a,b,c))
    return result

def align(root, out):
    root=Path(root);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    rows=json.loads((root/"recording_manifest.json").read_text())
    groups=defaultdict(list)
    for r in rows:groups[r["scene"]].append(r)
    if sorted(groups)!=[f"S{i:02}" for i in range(1,13)]:raise ValueError("Expected 12 scenes")
    raw=pcm(root/"KHAWF_EP1_MASTER.wav"); master_offset=0; timeline=[]; all_captions=[]
    for sid in sorted(groups):
        scene=pcm(root/"scenes"/f"{sid}.wav")
        at=raw.find(scene,master_offset)
        if at<0 or at%2 or any(raw[master_offset:at]):raise ValueError(f"Master mismatch: {sid}")
        if timeline:timeline[-1]["end_sample"]=at//2
        local=0; lines=[]
        for row in groups[sid]:
            lid=row["line_id"]
            if not re.fullmatch(r"S\d{2}_L\d+_[A-Z0-9]+",lid):raise ValueError("Bad line ID")
            line=pcm(root/"lines"/sid/(lid+".wav"))
            i=scene.find(line,local)
            if i<0 or i%2 or any(scene[local:i]):raise ValueError(f"PCM alignment failed: {lid}")
            start=(at+i)//2;end=(at+i+len(line))//2
            lines.append({"id":lid,"speaker":row["voice_id"],"start_sample":start,"end_sample":end})
            all_captions.extend(captions(row["text"],start,end))
            local=i+len(line)
        if any(scene[local:]):raise ValueError(f"Unexpected trailing sound: {sid}")
        timeline.append({"id":sid,"start_sample":at//2,"end_sample":(at+len(scene))//2,"lines":lines})
        master_offset=at+len(scene)
    if master_offset!=len(raw):raise ValueError("Master trailing PCM not represented")
    for s in timeline:
        s["start_frame"]=round(s["start_sample"]*FPS/24000)
        s["end_frame"]=round(s["end_sample"]*FPS/24000)
    with (out/"captions.srt").open("w",encoding="utf-8") as f:
        for i,(a,b,t) in enumerate(all_captions,1):
            f.write(f"{i}\n{timestamp(a)} --> {timestamp(b)}\n{t}\n\n")
    data={"fps":FPS,"sample_rate":24000,"total_samples":len(raw)//2,
          "total_frames":round(len(raw)//2*FPS/24000),"scenes":timeline,"line_count":len(rows),
          "caption_timing":"PCM exact line boundaries; subdivisions by text length"}
    (out/"timeline.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    subprocess.run(["ffmpeg","-y","-v","error","-i",str(root/"KHAWF_EP1_MASTER.wav"),"-c:a","flac",str(out/"master.flac")],check=True)
    # Verify FLAC decoded PCM is identical to the new recording, not altered.
    decoded=subprocess.check_output(["ffmpeg","-v","error","-i",str(out/"master.flac"),"-f","s16le","-acodec","pcm_s16le","-"])
    if decoded != raw:raise RuntimeError("Lossless audio validation failed.")
    print(f"Verified {len(rows)} lines, {len(timeline)} scenes, {len(raw)/48000:.6f}s, {data['total_frames']} frames.",flush=True)
    return data

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root");p.add_argument("out");a=p.parse_args();align(a.root,a.out)
