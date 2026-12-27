---
name: mcv-film-studio
description: Plan, design, animate, review, resume and assemble original or authorized 2D films using MCV Anime Engine and a structured project manifest. Use when a creator or coding agent needs a model selection, character continuity, cinematic storyboard, Colab runtime setup, shot prompts, checkpoint recovery or final editing.
---

# MCV Film Studio

## Install / discovery

Clone the public MCV repository into an authorized workspace. Read the root AGENTS.md, [MCP connection guide](../../docs/MCP.md), and [style catalogue](../../docs/STYLES.md). Use the generic Studio.ipynb interface or Python module from the root.

```bash
python -m studio.cli --project /path/to/project catalog
python -m studio.cli --project /path/to/project preflight
```

Create project.json using examples/studio/project.json as the contract. When using external agents, share only the project brief, authorized reference images and the project directory. Use the catalogue output to choose a supported model. For CPU-only import and review, install Pillow and FFmpeg if missing. For local generation, use `python -m studio.install /path/to/runtime`; it pins the ComfyUI and GGUF revisions, preserves host CUDA torch and isolates dependencies. Do not install providers or models not specified by the project/owner. Keep cache separate from production and check free RAM/VRAM/disk before loading.

## Agent decisions

1. Translate the user's story or dialogue into a timed shot plan, not a fixed universal script. Verify rights and intended style. Lock distinct cast IDs, clothing and proportions, locations and lighting.
2. Write project.json: choose a named style ID or custom direction, model IDs, dialogue per shot, one prompt per board, one specific movement prompt per shot, negative prompt, seed and exact integer frames at 24 fps (12–96 per shot). Split longer events into separate motivated cuts. Keep 180-degree screen direction and consistent identity. Supply relative image paths when importing. Do not insert URLs or executable code into manifest inputs.
   Export the screenplay and recording sheet with the screenplay tool; use the optional local Qwen pilot only if explicitly authorized.
3. Run design and show reference sheets. Review front, other views and expressions before explicit design approval.
4. Run boards, show review sheets; check anatomy, identity, camera geography, composition and narrative order before explicit board approval.
5. Request one motion draft. Native Wan local output is 576×320 at 16 fps; hosted A14B is a separate manual handoff with real quota. Never treat the two as equivalent. Review flicker, face, clothing, anatomy, frame continuity and action before accepting a clip.
6. Run status to identify missing verified clips. Accept only explicitly approved videos, never merely because a file exists. Continue with missing shots. Save checkpoint.zip to permitted durable storage. Don't silently publish.
7. Assemble after all shots accepted. Optional user-provided, timeline-aligned audio and SRT mux are supported. Check playback and captions; no automatic speech, music, sound effects or lip sync promised. Original music or effects must be separately authorized/licensed; never fetch protected recordings.
8. Distinguish CPU validation, real GPU execution and human approval. Report actual timing/resources, code revision, model, native size and pending work.

## Tool contract

The real MCP server (`python -m studio.mcp_server`) exposes scoped project tools. `studio.cli`: catalog, styles, preflight, screenplay, draft-story, design, approve design, boards, approve boards, motion --limit 1, accept ID VIDEO, status, assemble, checkpoint, restore ZIP. Invoke via explicit argument arrays rather than arbitrary command strings. Machine-readable catalogue and project schema fields are in studio/project.py. All generated assets are local; manual approval gates bind input/output hashes.

Use the compatible hardware and provider terms. When a quota is exhausted, stop. Never invent elapsed time, percentage or quality certification.
