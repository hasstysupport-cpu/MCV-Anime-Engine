"""MCV's real local stdio MCP server. Explicit workspace and compute permissions."""
import json
import os
import re
import signal
import subprocess
import sys
import threading
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from studio import project as p
from studio.styles import STYLES
from tools import shotpack

mcp=FastMCP("MCV Film Studio")
REPO=Path(__file__).resolve().parents[1]
LOCK=threading.RLock()


def project_root(project):
    p.valid_id(project,"project directory")
    configured=os.environ.get("MCV_PROJECTS_ROOT")
    if not configured:raise ValueError("Configure MCV_PROJECTS_ROOT in the MCP host")
    base=Path(configured).expanduser()
    if not base.is_absolute():raise ValueError("MCV_PROJECTS_ROOT must be absolute")
    base=base.resolve();base.mkdir(parents=True,exist_ok=True)
    candidate=base/project
    if candidate.is_symlink():raise ValueError("Project directory may not be a symlink")
    path=candidate.resolve()
    if not path.is_relative_to(base) or path==base:raise ValueError("Project must stay in the configured workspace")
    path.mkdir(exist_ok=True)
    return path


def runtime():
    configured=os.environ.get("MCV_RUNTIME_ROOT")
    if not configured:
        raise ValueError("Configure MCV_RUNTIME_ROOT for local model stages")
    path=Path(configured).expanduser()
    if not path.is_absolute():raise ValueError("MCV_RUNTIME_ROOT must be absolute")
    return path.resolve()


def permission(gpu=False):
    if os.environ.get("MCV_ALLOW_LOCAL_MODELS")!="1":raise PermissionError("Host has not authorized local model installation or inference")
    if gpu and os.environ.get("MCV_ALLOW_GPU")!="1":raise PermissionError("Host has not authorized GPU execution")


def execute(root,args,python=None,install=False):
    # No arbitrary command or extra flag comes from the caller.
    logs=root/"logs";logs.mkdir(exist_ok=True)
    log=logs/"mcp-stage.log"
    if install:cmd=[str(python or sys.executable),"-m","studio.install",*map(str,args)]
    else:cmd=[str(python or sys.executable),"-u","-m","studio.cli","--project",str(root),*map(str,args)]
    with LOCK,log.open("ab") as out:
        proc=subprocess.Popen(cmd,cwd=REPO,stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        try:code=proc.wait(timeout=3600)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid,signal.SIGTERM)
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
            raise TimeoutError("Stage timed out; existing checkpoints preserved")
    with log.open("rb") as f:
        f.seek(max(0,f.seek(0,2)-12000));tail=f.read().decode("utf-8",errors="replace")
    if code:raise RuntimeError(f"MCV stage failed ({code}). Log tail: {tail[-4000:]}")
    return {"ok":True,"project":root.name,"log_tail":tail[-6000:]}


@mcp.tool()
def list_styles() -> dict:
    """Return named art directions, palettes, prompts and recommended backends."""
    return STYLES


@mcp.tool()
def list_models() -> dict:
    """Return supported image/motion modes and experimental status."""
    return p.CATALOG


@mcp.tool()
def read_project(project:str) -> dict:
    """Read a project manifest within the explicitly configured workspace."""
    with LOCK:return p.load(project_root(project))


@mcp.tool()
def write_plan(project:str, plan:dict, replace:bool=False) -> dict:
    """Validate an agent-authored original film plan and save it. No compute or upload."""
    root=project_root(project)
    with LOCK:
        path=root/"project.json"
        if path.exists() and not replace:raise ValueError("Project exists; review and explicitly set replace=true to update it")
        p.validate(plan,root)
        shotpack.atomic_json(path,plan)
        return {"project":project,"shots":len(plan["shots"]),"seconds":sum(x["frames"] for x in plan["shots"])/24}


@mcp.tool()
def preflight(project:str) -> dict:
    """Check the actual system resources and selected model profile."""
    root=project_root(project);plan=p.load(root)
    return {"project":plan["title"],"resources":p.resource_report(root),"image":p.CATALOG[plan["image_model"]],"motion":p.CATALOG[plan["motion_model"]],"shots":len(plan["shots"])}


@mcp.tool()
def install_runtime(project:str, profile:str="comfy") -> dict:
    """Install a reviewed pinned runtime only if host explicitly authorizes local models."""
    if profile not in ("comfy","sdxl","planner"):raise ValueError("Unknown runtime profile")
    permission(gpu=profile!="planner")
    return execute(project_root(project),[runtime(),"--profile",profile],install=True)


@mcp.tool()
def draft_story(project:str,brief:str,style_id:str="cel-classic",max_shots:int=4,device:str="cpu",image_model:str="flux-klein",motion_model:str="wan4") -> dict:
    """Generate an unreviewed small screenplay draft with the optional local planner."""
    permission(gpu=device=="gpu")
    if device not in ("cpu","gpu") or not 1<=max_shots<=8 or len(brief)>20000:raise ValueError("Invalid pilot parameters")
    root=project_root(project)
    brief_path=root/"preproduction"/"brief.txt";brief_path.parent.mkdir(exist_ok=True)
    brief_path.write_text(brief,encoding="utf-8")
    py=runtime()/"venv-planner/bin/python"
    if not py.exists():raise ValueError("Install the planner profile first")
    return execute(root,["--cache",runtime(),"draft-story","--brief-file",brief_path,"--style",style_id,"--limit",max_shots,"--device",device,"--image-model",image_model,"--motion-model",motion_model],py)


@mcp.tool()
def run_stage(project:str,stage:str,shot_limit:int=1) -> dict:
    """Run fixed stages. Local GPU calls require host authorization. Never implicitly approve or upload."""
    if stage not in ("screenplay","design","boards","motion","status","assemble","share","checkpoint"):raise ValueError("Unsupported stage")
    if type(shot_limit) is not int or not 1<=shot_limit<=100:raise ValueError("Invalid shot limit")
    root=project_root(project);plan=p.load(root)
    local=((stage=="design" and p.CATALOG[plan["image_model"]]["local"] and any(not x.get("reference") for group in ("characters","locations") for x in plan[group])) or
           (stage=="boards" and p.CATALOG[plan["image_model"]]["local"] and any(not s.get("reference") for s in plan["shots"])) or
           (stage=="motion" and p.CATALOG[plan["motion_model"]]["local"]))
    prefix=[];py=None
    if local:
        permission(gpu=True)
        rt=runtime();profile="sdxl" if stage in ("design","boards") and plan["image_model"] in ("animagine-xl","sdxl-base") else "comfy"
        py=rt/("venv-sdxl" if profile=="sdxl" else "venv")/"bin/python"
        if not py.exists():raise ValueError("Install the selected runtime profile first")
        prefix=["--cache",rt,"--comfy",rt/"ComfyUI"]
    return execute(root,[*prefix,stage,*(["--limit",shot_limit] if stage=="motion" else [])],py)


@mcp.tool()
def approve_stage(project:str,stage:str,reviewed:bool=False) -> dict:
    """Record a human's explicit visual approval; do not call based on file presence alone."""
    if not reviewed or stage not in ("design","boards"):raise ValueError("Explicit visual approval is required")
    return execute(project_root(project),["approve",stage])


@mcp.tool()
def accept_clip(project:str,shot_id:str,video_relative_path:str,reviewed:bool=False) -> dict:
    """Accept a visually reviewed clip located inside the project."""
    if not reviewed:raise ValueError("Explicit visual approval is required")
    root=project_root(project);p.valid_id(shot_id,"shot ID")
    video=p.asset_path(root,video_relative_path)
    return execute(root,["accept",shot_id,video])


@mcp.tool()
def restore_checkpoint(project:str,archive_relative_to_root:str) -> dict:
    """Restore a ZIP from the configured workspace into an empty project directory."""
    root=project_root(project);archive=p.asset_path(root.parent,archive_relative_to_root)
    # execute() creates logs inside the project; restore requires it to be empty.
    with LOCK:
        from studio.cli import restore
        # Suppress stdout; stdio is reserved for MCP protocol messages.
        import contextlib,io
        with contextlib.redirect_stdout(io.StringIO()):restore(root,archive)
    return {"project":project,"restored":True}


if __name__=="__main__":
    mcp.run(transport="stdio")
