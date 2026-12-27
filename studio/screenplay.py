"""Export the agent-authored screenplay and exact shot plan, independent of rendering."""
import csv
import json
from pathlib import Path

def export(root,plan):
    dest=root/"preproduction";dest.mkdir(exist_ok=True)
    text=[f"# {plan['title']}","",plan.get("logline",""),"",f"Style: {plan.get('style_id','custom')} — {plan['style']}","", "## Cast"]
    text.extend(f"- **{a['id']}** — {a['description']}" for a in plan["characters"])
    text+=["","## Locations"]
    text.extend(f"- **{a['id']}** — {a['description']}" for a in plan["locations"])
    text+=["","## Screenplay and shot breakdown"]
    start=0;lines=[]
    for shot in plan["shots"]:
        end=start+shot["frames"]
        text += ["",f"### {shot['id']} · {start/24:.3f}–{end/24:.3f}s · {shot.get('scene','Scene')}",shot.get("action",shot["board_prompt"]),"",f"**Camera/board:** {shot['board_prompt']}",f"**Motion:** {shot['motion_prompt']}"]
        for line in shot.get("dialogue",[]):
            text.append(f"- **{line['speaker']}**: {line['text']}")
            lines.append([shot["id"],start,end,line["speaker"],line["text"],line.get("performance","")])
        start=end
    text+=["",f"Total duration: {start/24:.3f} seconds at 24 FPS.","Dialogue ranges are shot windows, not verified word timing. Record and align audio before publishing."]
    (dest/"screenplay.md").write_text("\n".join(text)+"\n",encoding="utf-8")
    with (dest/"dialogue.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f);writer.writerow(["shot","start_frame","end_frame","speaker","line","performance"]);writer.writerows(lines)
    print("Screenplay:",dest/"screenplay.md","Dialogue recording sheet:",dest/"dialogue.csv",flush=True)
    return dest
