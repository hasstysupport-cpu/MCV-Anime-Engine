# Production workflow | one shot at a time

The GPU should generate individual shots; CPU/FFmpeg handles checking and assembly. Save every accepted clip outside any ephemeral workspace. Do not re-render approved shots, join unrelated cuts inside a diffusion request, or infer that a finished file means its art is approved.

## 1. Lock character and scene references

Use a front, three-quarter, side and rear turnaround plus expressions, hands, clothing and a named color palette. One identity per cast ID. Choose correct costume, age and lighting for each scene. Establish environment geography and screen direction before motion. Review every storyboard at delivery aspect ratio. Keep reference images and the asset manifest together.

## 2. Validate and animate

For a folder containing `shot_manifest.json` and the referenced images:

```bash
python tools/shotpack.py --pack /path/to/extracted-pack check
python tools/shotpack.py --pack /path/to/extracted-pack --clips /path/to/checkpoints status
```

Manifest format: see [schema](../examples/shot_manifest.schema.json); actual validation verifies IDs, frame counts, contiguous cut boundaries, image SHA256 and safe relative paths. The manifest carries a distinct prompt and optional negative prompt per shot, duration derived from frame count, and a relative board path. Use your own original/authorized media; this repo does not need a private story pack to test.

Open the [Motion Lab](https://huggingface.co/spaces/mmmbfr/MCV-Anime-Engine) when GPU allocation is available. For each shot:

- Upload its reference; enter its **individual motion prompt** and negative prompt.
- Use the planned duration rounded up to a supported native length; keep the reviewed camera framing, aspect ratio, character pose and direction. Generate one movement beat per request. If longer than the model's supported duration, split at a deliberate cut and rebuild the manifest first.
- Inspect the generated clip at normal speed and frame-by-frame: facial features, eye alignment, hair, anatomy, clothes, shadows, background, temporal flicker and motion. Reject morphing, extra limbs, random camera changes and still clips that should have action.
- After explicit visual approval download the result and record it with:

```bash
python tools/shotpack.py --pack /path/to/extracted-pack --clips /path/to/checkpoints accept S01_001 /path/to/download.mp4
```

This command normalizes to 1280×720, manifest FPS, and exact cut length. It rejects clips that are too short rather than padding them into slideshows (up to one native frame is permitted solely for FPS rounding). This is delivery scaling, not native HD generation. It saves the clip and hash-bound metadata atomically. It does not use GPU, upload or call a paid API. A modified manifest or corrupted checkpoint invalidates approval; preserve the original manifest.

## 3. Assemble

Run `status` again; it prints the approved IDs, remaining IDs, total and next shot. Only when all shots are present:

```bash
python tools/shotpack.py --pack /path/to/extracted-pack --clips /path/to/checkpoints assemble outputs/sequence.mp4
```

The new tool creates a **silent** cut-accurate sequence, verifies the total decoded frame count, and refuses missing/unverified clips. To add exact dialogue and captions, use the [Studio workflow](STUDIO.md) with aligned source files or an editor with your reviewed timeline. Do not generate fictional speech to fill gaps or claim audio-conditioned lip sync. Test any interpolation or upscaler on a single shot first; never interpolate across cuts. Check captions against the actual waveform and keep the rights of every audio/visual asset documented.

## 4. Recovery and QA

- 429/503: stop when a quota is exhausted; transient file downloads can use bounded retries in the existing asset downloader.
- SIGKILL: retain verified files, separate model stages, reduce memory pressure, rerun only the missing stage.
- Protobuf/CLIP errors: retain full logs and interpreter/package versions; use isolated versioned runtime and verify imports before generating. Never blindly downgrade core packages in the notebook host.
- Keep original boards, shot manifests, accepted clip hashes, audio/captions, and export metadata together in your own permitted storage.
- Before publication, check rights, full playback, subtitle alignment, volume levels, exact duration, and shot continuity.

## Phone-friendly share version

After assembling a verified captioned master, run `python -m studio.cli --project projects/my-film share`. This adds the aligned SRT visibly to every intended frame of a separate `exports/share.mp4`; the master keeps its selectable caption track. Use FFmpeg with libass and an appropriate font, and review the decoded captioned frames and audio.
