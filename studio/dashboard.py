"""Safe, static HTML dashboard for the notebook; statuses derive from files."""
import html
import subprocess
from pathlib import Path
from studio import project as p
from tools import shotpack

def dashboard(root):
    root=Path(root).resolve()
    plan=p.load(root)
    esc=html.escape
    resources=p.resource_report(root)
    total=len(plan["shots"]); ready=0; drafts=0; design=False; boards=False
    for stage in ("design","boards"):
        try:
            p.require_approval(root,plan,stage)
            if stage=="design":design=True
            else:boards=True
        except (ValueError,OSError,KeyError):pass
    if boards:
        pack,sha=p.verified_manifest(root,plan)
        ready=sum(shotpack.approved(root/"approved",shot,sha,24) for shot in pack["shots"])
        for shot in pack["shots"]:
            try:
                vid=root/"drafts"/(shot["id"]+".mp4")
                meta=p.read(vid.with_suffix(".json"))
                sig=p.fingerprint({"manifest":sha,"model":plan["motion_model"],"steps":plan.get("motion_steps",20),"shot":shot})
                drafts+=int(meta=={"signature":sig,"sha256":shotpack.digest(vid)})
            except (OSError,ValueError,KeyError):pass
    secs=sum(row["frames"] for row in plan["shots"])/24
    # Final export may have gone stale after changes; verify current clip state and exact video frame count.
    exported=False
    if ready==total and boards:
        try:
            target=root/"exports"/("final.mp4" if any(plan.get("post",{}).values()) else "silent.mp4")
            record=p.read(root/"exports"/"export.json")
            exported=(record["signature"]==p.export_signature(root,plan,pack,sha) and record["sha256"]==shotpack.digest(target) and shotpack.probe(target)==(pack["frames"],24,1280,720))
        except (OSError,ValueError,KeyError,IndexError,TypeError, subprocess.CalledProcessError):pass
    stages=[("01","DESIGN","مراجع معتمدة" if design else "بانتظار المراجعة",design),
            ("02","BOARDS","كادرات معتمدة" if boards else "بانتظار المراجعة",boards),
            ("03","MOTION",f"{drafts} verified local drafts",drafts>0),
            ("04","REVIEW",f"{ready}/{total} accepted clips",ready==total),
            ("05","EXPORT","Verified output" if exported else "Pending",exported)]
    panels="".join(f"<div style='background:#19243a;border:1px solid {'#68c6a2' if ok else '#34445c'};padding:14px;border-radius:12px;min-width:110px'><small style='color:#d0b477'>{num}</small><br><b>{name}</b><br><small style='color:#cbd5e1'>{esc(state)}</small></div>" for num,name,state,ok in stages)
    tiles=[("GPU",resources.get("gpu") or "Not assigned"),("VRAM free",str(resources.get("vram_free_gib","—"))+" GiB"),("RAM free",str(resources.get("ram_free_gib","—"))+" GiB"),("SSD free",str(resources["disk_free_gib"])+" GiB"),("CPU cores",str(resources["cpu"]))]
    stats="".join(f"<div style='background:#131b2c;padding:12px;border-radius:10px;border:1px solid #34445c'><small style='color:#94a3b8'>{esc(k)}</small><br><b>{esc(v)}</b></div>" for k,v in tiles)
    percent=round(100*ready/total)
    return f"""<div style="font:14px system-ui;background:linear-gradient(145deg,#0b1220,#1e2e48);border:1px solid #566781;border-radius:18px;color:#e8edf5;padding:20px">
<div style="font-size:12px;letter-spacing:.22em;color:#d0b477">✦ MCV STUDIO / PROJECT CONTROL</div>
<h2 style="color:#fff3d1;margin:8px 0">{esc(plan['title'])}</h2>
<div style="color:#bccfe6">{total} shots · {secs:.3f}s · 24 fps delivery · {esc(plan['image_model'])} → {esc(plan['motion_model'])}</div>
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px;margin:16px 0">{panels}</div>
<div style="display:flex;justify-content:space-between"><strong>Approved shots</strong><b>{ready}/{total} • {percent}%</b></div>
<div style="height:10px;background:#334155;border-radius:6px;margin:8px 0"><div style="background:linear-gradient(90deg,#8fdda9,#f0d397);width:{percent}%;height:10px;border-radius:6px"></div></div>
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px;margin-top:18px">{stats}</div>
<p style="font-size:12px;color:#a5b4c9">Progress is based on hash-verified accepted clips, not estimated diffusion progress. GPU quotas apply.</p>
</div>"""
