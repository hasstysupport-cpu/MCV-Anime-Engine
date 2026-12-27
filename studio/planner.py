"""Optional local text model for a SMALL original screenplay/shot-plan draft.

Not required when a human or existing agent already provides a project JSON.
"""
import json
import os
from pathlib import Path
from studio import project as p
from studio.styles import STYLES

MODEL="Qwen/Qwen2.5-1.5B-Instruct"
REV="989aa7980e4cf806f80c7fef2b1adb7bc71aa306"

def instructions(brief,style_id,limit):
    directions=STYLES[style_id]["prompt"] if style_id!="custom" else "creator-defined art direction"
    return [
        {"role":"system","content":"You are a film preproduction assistant. Write an original or user-authorized pilot, not executable code. Return one valid compact JSON object only. Include title, logline, style (brief plain text), characters (list of {id,description}), locations (list of {id,description}), shots (list of {id,frames,seed,characters,location,scene,action,board_prompt,motion_prompt,negative_prompt,dialogue}). Each ID is an ASCII identifier. Every duration 12..96 integer frames at 24 fps. Dialogue is a list of {speaker,text,performance}, speaker must be character ID or NARRATOR. Every shot has a fixed camera and one concrete motion beat. Preserve character identity. Do not claim this is a final screenplay."},
        {"role":"user","content":f"Film brief: {brief}\nStyle: {directions}\nCreate a first pilot of at most {limit} shots. Every shot must have unique IDs and valid references. Return JSON only."}
    ]

def draft(root,brief,style_id,limit,device,image_model,motion_model,cache):
    if style_id not in {"custom",*STYLES}:raise ValueError("Unknown style")
    if not 1<=limit<=8:raise ValueError("Local pilot draft limit is 1–8 shots. Expand with your agent afterwards.")
    if not brief.strip():raise ValueError("A film brief is required")
    root.mkdir(parents=True,exist_ok=True)
    status=p.resource_report(cache)
    if status.get("ram_free_gib",0)<7 or status["disk_free_gib"]<5:
        raise RuntimeError("Local planner needs sufficient RAM and disk; use the existing agent plan slot instead.")
    import torch
    from transformers import AutoTokenizer,AutoModelForCausalLM
    if device=="gpu" and (not torch.cuda.is_available() or status.get("vram_free_gib",0)<5):raise RuntimeError("Planner GPU unavailable")
    where="cuda" if device=="gpu" else "cpu"
    os.environ.setdefault("HF_HUB_DISABLE_XET","1")
    print("MCV_STATUS Loading pinned Qwen text planner (draft only)",flush=True)
    tokenizer=AutoTokenizer.from_pretrained(MODEL,revision=REV,cache_dir=cache/"hf")
    model=AutoModelForCausalLM.from_pretrained(MODEL,revision=REV,cache_dir=cache/"hf",torch_dtype=torch.float16 if device=="gpu" else torch.float32,low_cpu_mem_usage=True).to(where)
    chat=tokenizer.apply_chat_template(instructions(brief,style_id,limit),tokenize=False,add_generation_prompt=True)
    inputs=tokenizer(chat,return_tensors="pt").to(where)
    print("MCV_STATUS Drafting screenplay JSON; duration depends on device",flush=True)
    with torch.inference_mode():out=model.generate(**inputs,max_new_tokens=2400,do_sample=False)
    raw=tokenizer.decode(out[0,inputs["input_ids"].shape[1]:],skip_special_tokens=True)
    path=root/"preproduction";path.mkdir(exist_ok=True);(path/"planner_raw.txt").write_text(raw,encoding="utf-8")
    try:
        data=json.loads(raw[raw.index("{"):raw.rindex("}")+1])
        data.update(schema_version=1,fps=24,image_model=image_model,motion_model=motion_model,style_id=style_id,character_views="basic",post={"audio":None,"captions":None})
        if len(data["shots"])>limit:raise ValueError("Too many shots")
        p.validate(data,root)
    except (ValueError,KeyError,TypeError) as exc:
        raise RuntimeError("Draft did not meet project schema. Raw response retained; ask an agent to repair it before applying.") from exc
    from tools import shotpack
    shotpack.atomic_json(path/"project.draft.json",data)
    print("Unreviewed draft:",path/"project.draft.json",flush=True)
    return path/"project.draft.json"
